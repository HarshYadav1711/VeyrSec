"""Assessment lifecycle. Every function here runs inside ONE database transaction opened by the route
(`db.write()` = BEGIN IMMEDIATE on SQLite, a FOR UPDATE row lock on the attempt on PostgreSQL), so the status check, revision compare and write are a single atomic step."""
import hashlib
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import hash_token
from app.db.models import (
    ActionEvent, Attempt, Decision, EvidenceItem, EvidenceLink, Finding, Note, Response, Result, RubricVersion,
    ScenarioVersion, StakeholderMessage,
)
from app.scenarios.loader import SCENARIO_KEY, canonical_hash
from app.scoring.engine import ENGINE_VERSION, score
from app.services.payloads import check_contradictions, evidence_fields, validate_payload

REPLY_MIN_CHARS = 20


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)  # naive UTC, as stored


# ---- lookup ---------------------------------------------------------------------------------------------------
def current_scenario(s: Session) -> tuple[ScenarioVersion, RubricVersion]:
    sv = s.scalar(select(ScenarioVersion).where(ScenarioVersion.key == SCENARIO_KEY).order_by(ScenarioVersion.id.desc()).limit(1))
    if sv is None:
        raise ApiError(503, "NOT_SEEDED", "Scenario content is not loaded.")
    rv = s.scalar(select(RubricVersion).where(RubricVersion.scenario_version_id == sv.id).order_by(RubricVersion.id.desc()).limit(1))
    return sv, rv


def owned_attempt(s: Session, attempt_id: str, token: str | None) -> Attempt:
    """Capability check. Missing cookie -> 401; any attempt that is not this cookie's -> 404 (no existence leak)."""
    if not token:
        raise ApiError(401, "NO_SESSION", "No assessment session. Start an attempt first.")
    q = select(Attempt).where(Attempt.id == attempt_id, Attempt.owner_token_hash == hash_token(token))
    if s.info.get("write"):
        q = q.with_for_update()  # PostgreSQL: serialize all writers of this attempt; no-op on SQLite (BEGIN IMMEDIATE does it)
    attempt = s.scalar(q)
    if attempt is None:
        raise ApiError(404, "NOT_FOUND", "Attempt not found.")
    return attempt


def require_open(attempt: Attempt) -> None:
    if attempt.status != "IN_PROGRESS":
        raise ApiError(409, "ATTEMPT_SUBMITTED", "This attempt has been submitted and can no longer change.")


def _evidence_by_code(s: Session, sv_id: int, codes: set[str]) -> dict[str, EvidenceItem]:
    if not codes:
        return {}
    rows = s.scalars(select(EvidenceItem).where(EvidenceItem.scenario_version_id == sv_id, EvidenceItem.code.in_(codes)))
    return {e.code: e for e in rows}


def opened_codes(s: Session, attempt_id: str) -> set[str]:
    return set(s.scalars(select(ActionEvent.ref_code).where(
        ActionEvent.attempt_id == attempt_id, ActionEvent.type == "EVIDENCE_OPENED")))


def _event(s: Session, attempt_id: str, type_: str, ref: str | None = None, detail: dict[str, Any] | None = None) -> None:
    seq = (s.scalar(select(func.max(ActionEvent.seq)).where(ActionEvent.attempt_id == attempt_id)) or 0) + 1
    s.add(ActionEvent(attempt_id=attempt_id, seq=seq, type=type_, ref_code=ref, detail=detail or {}))


def _touch(s: Session, attempt: Attempt) -> None:
    s.execute(update(Attempt).where(Attempt.id == attempt.id, Attempt.status == "IN_PROGRESS").values(updated_at=utcnow()))
    s.refresh(attempt)


def _stale(code: str, current: dict[str, Any] | None) -> ApiError:
    return ApiError(409, "STALE_REVISION", f"{code} changed since you loaded it. Review the current version.", current=current)


# ---- attempts -------------------------------------------------------------------------------------------------
def create_attempt(s: Session, token: str) -> Attempt:
    sv, rv = current_scenario(s)
    attempt = Attempt(id=str(uuid.uuid4()), scenario_version_id=sv.id, rubric_version_id=rv.id,
                      owner_token_hash=hash_token(token), status="IN_PROGRESS", created_at=utcnow(), updated_at=utcnow())
    s.add(attempt)
    s.flush()
    _event(s, attempt.id, "ATTEMPT_STARTED")
    return attempt


def latest_attempt(s: Session, token: str) -> Attempt | None:
    return s.scalar(select(Attempt).where(Attempt.owner_token_hash == hash_token(token))
                    .order_by(Attempt.created_at.desc(), Attempt.id.desc()).limit(1))


def _records(s: Session, attempt: Attempt):  # noqa: ANN202
    decisions = {d.finding_code: d for d in s.scalars(select(Decision).where(Decision.attempt_id == attempt.id))}
    responses = {r.message_code: r for r in s.scalars(select(Response).where(Response.attempt_id == attempt.id))}
    return decisions, responses


def completeness(s: Session, attempt: Attempt, decisions: dict[str, Decision], responses: dict[str, Response]) -> list[dict[str, Any]]:
    missing: list[dict[str, Any]] = []
    for f in s.scalars(select(Finding).where(Finding.scenario_version_id == attempt.scenario_version_id).order_by(Finding.sort_order)):
        if f.code not in decisions:
            missing.append({"kind": "decision", "code": f.code, "fields": [], "message": f"{f.title}: no decision saved."})
    for m in s.scalars(select(StakeholderMessage).where(StakeholderMessage.scenario_version_id == attempt.scenario_version_id)
                       .order_by(StakeholderMessage.sort_order)):
        names = [f["name"] for f in m.options["fields"]]
        r = responses.get(m.code)
        unset = [n for n in names if not r or n not in r.choices]
        if unset:
            missing.append({"kind": "response_choices", "code": m.code, "fields": unset,
                            "message": f"{m.subject}: choose a position for each question."})
        if not r or r.status != "READY":
            missing.append({"kind": "response_reply", "code": m.code, "fields": [],
                            "message": f"{m.subject}: written reply not marked ready (at least {REPLY_MIN_CHARS} characters)."})
    return missing


def attempt_state(s: Session, attempt: Attempt) -> dict[str, Any]:
    decisions, responses = _records(s, attempt)
    notes = {e.code: n for n, e in s.execute(select(Note, EvidenceItem).join(EvidenceItem, Note.evidence_item_id == EvidenceItem.id)
                                              .where(Note.attempt_id == attempt.id))}
    sv, rv = s.get(ScenarioVersion, attempt.scenario_version_id), s.get(RubricVersion, attempt.rubric_version_id)
    missing = completeness(s, attempt, decisions, responses)
    return {
        "id": attempt.id, "status": attempt.status, "scenario": f"{sv.key}@{sv.version}", "rubric": f"{rv.definition['key']}@{rv.version}",
        "created_at": attempt.created_at, "updated_at": attempt.updated_at, "submitted_at": attempt.submitted_at,
        "opened_evidence": sorted(opened_codes(s, attempt.id)),
        "decisions": {c: {"payload": d.payload, "revision": d.revision, "updated_at": d.updated_at} for c, d in decisions.items()},
        "responses": {c: {"choices": r.choices, "draft_text": r.draft_text, "status": r.status, "revision": r.revision,
                          "updated_at": r.updated_at} for c, r in responses.items()},
        "notes": {c: {"text": n.text, "revision": n.revision, "updated_at": n.updated_at} for c, n in notes.items()},
        "completeness": {"complete": not missing, "missing": missing},
    }


# ---- evidence -------------------------------------------------------------------------------------------------
def evidence_list(s: Session, attempt: Attempt) -> list[dict[str, Any]]:
    opened = opened_codes(s, attempt.id)
    items = s.scalars(select(EvidenceItem).where(EvidenceItem.scenario_version_id == attempt.scenario_version_id)
                      .order_by(EvidenceItem.sort_order))
    return [{"code": e.code, "type": e.type, "title": e.title, "source": e.source, "occurred_at": e.occurred_at,
             "opened": e.code in opened} for e in items]


def open_evidence(s: Session, attempt: Attempt, code: str) -> dict[str, Any]:
    item = _evidence_by_code(s, attempt.scenario_version_id, {code}).get(code)
    if item is None:
        raise ApiError(404, "UNKNOWN_EVIDENCE", f"Evidence {code} does not exist in this scenario.")
    if attempt.status == "IN_PROGRESS" and code not in opened_codes(s, attempt.id):
        _event(s, attempt.id, "EVIDENCE_OPENED", code)  # first open only; repeats add nothing
        _touch(s, attempt)
    return {"code": item.code, "type": item.type, "title": item.title, "source": item.source,
            "occurred_at": item.occurred_at, "opened": True, "format": item.format, "content": item.content}


def _require_opened_known(s: Session, attempt: Attempt, codes: set[str]) -> dict[str, EvidenceItem]:
    found = _evidence_by_code(s, attempt.scenario_version_id, codes)
    unknown = sorted(codes - found.keys())
    if unknown:
        raise ApiError(422, "UNKNOWN_EVIDENCE", f"Evidence not in this scenario: {', '.join(unknown)}.", evidence=unknown)
    unopened = sorted(codes - opened_codes(s, attempt.id))
    if unopened:
        raise ApiError(422, "EVIDENCE_NOT_OPENED", f"Open the evidence before citing it: {', '.join(unopened)}.", evidence=unopened)
    return found


# ---- saves ----------------------------------------------------------------------------------------------------
def save_decision(s: Session, attempt: Attempt, code: str, raw: dict[str, Any], base_revision: int) -> tuple[dict[str, Any], bool]:
    require_open(attempt)
    finding = s.scalar(select(Finding).where(Finding.scenario_version_id == attempt.scenario_version_id, Finding.code == code))
    if finding is None:
        raise ApiError(404, "UNKNOWN_FINDING", f"Finding {code} does not exist in this scenario.")
    payload = validate_payload(code, finding.field_schema, raw)
    check_contradictions(code, payload)
    linked = {(f, c) for f in evidence_fields(finding.field_schema) for c in payload[f]}
    items = _require_opened_known(s, attempt, {c for _, c in linked})

    current = s.scalar(select(Decision).where(Decision.attempt_id == attempt.id, Decision.finding_code == code))
    view = lambda d: {"payload": d.payload, "revision": d.revision, "updated_at": d.updated_at}  # noqa: E731
    if current is not None and current.payload == payload:
        return view(current), False  # identical content: success without a bump (also makes lost-response retries safe)
    if current is None and base_revision != 0:
        raise _stale(code, None)
    if current is not None and current.revision != base_revision:
        raise _stale(code, view(current))

    if current is None:
        current = Decision(attempt_id=attempt.id, finding_code=code, payload=payload, revision=1, updated_at=utcnow())
        s.add(current)
        s.flush()
    else:
        # Guarded update: succeeds only against the revision we just read (belt and braces under BEGIN IMMEDIATE).
        updated = s.execute(update(Decision).where(Decision.id == current.id, Decision.revision == base_revision)
                            .values(payload=payload, revision=base_revision + 1, updated_at=utcnow()))
        if updated.rowcount != 1:
            raise _stale(code, None)
        s.refresh(current)
        s.execute(delete(EvidenceLink).where(EvidenceLink.decision_id == current.id))
    for field, ev_code in sorted(linked):
        s.add(EvidenceLink(decision_id=current.id, field_name=field, evidence_item_id=items[ev_code].id))
    _event(s, attempt.id, "DECISION_SAVED", code, {"revision": current.revision, "payload": payload})
    _touch(s, attempt)
    return view(current), True


def save_response(s: Session, attempt: Attempt, code: str, choices: dict[str, str], draft_text: str, status: str,
                  base_revision: int) -> tuple[dict[str, Any], bool]:
    require_open(attempt)
    message = s.scalar(select(StakeholderMessage).where(StakeholderMessage.scenario_version_id == attempt.scenario_version_id,
                                                        StakeholderMessage.code == code))
    if message is None:
        raise ApiError(404, "UNKNOWN_MESSAGE", f"Message {code} does not exist in this scenario.")
    valid = {f["name"]: {o["id"] for o in f["options"]} for f in message.options["fields"]}
    bad = sorted(n for n, v in choices.items() if n not in valid or v not in valid[n])
    if bad:
        raise ApiError(422, "INVALID_CHOICE", "Unknown field or option.", fields=[{"loc": ["choices", n], "message": "not a valid option"} for n in bad])
    if status == "READY" and (set(choices) != set(valid) or len(draft_text.strip()) < REPLY_MIN_CHARS):
        raise ApiError(422, "RESPONSE_NOT_READY",
                       f"READY needs a choice for every question and a reply of at least {REPLY_MIN_CHARS} characters.")
    current = s.scalar(select(Response).where(Response.attempt_id == attempt.id, Response.message_code == code))
    view = lambda r: {"choices": r.choices, "draft_text": r.draft_text, "status": r.status, "revision": r.revision,  # noqa: E731
                      "updated_at": r.updated_at}
    if current is not None and (current.choices, current.draft_text, current.status) == (choices, draft_text, status):
        return view(current), False
    if current is None and base_revision != 0:
        raise _stale(code, None)
    if current is not None and current.revision != base_revision:
        raise _stale(code, view(current))
    if current is None:
        current = Response(attempt_id=attempt.id, message_code=code, choices=choices, draft_text=draft_text, status=status,
                           revision=1, updated_at=utcnow())
        s.add(current)
    else:
        updated = s.execute(update(Response).where(Response.id == current.id, Response.revision == base_revision)
                            .values(choices=choices, draft_text=draft_text, status=status, revision=base_revision + 1, updated_at=utcnow()))
        if updated.rowcount != 1:
            raise _stale(code, None)
        s.refresh(current)
    s.flush()
    _event(s, attempt.id, "RESPONSE_SAVED", code, {"revision": current.revision, "choices": choices, "status": status})
    _touch(s, attempt)
    return view(current), True


def save_note(s: Session, attempt: Attempt, code: str, text: str, base_revision: int) -> tuple[dict[str, Any], bool]:
    require_open(attempt)
    item = _evidence_by_code(s, attempt.scenario_version_id, {code}).get(code)
    if item is None:
        raise ApiError(404, "UNKNOWN_EVIDENCE", f"Evidence {code} does not exist in this scenario.")
    _require_opened_known(s, attempt, {code})
    current = s.scalar(select(Note).where(Note.attempt_id == attempt.id, Note.evidence_item_id == item.id))
    view = lambda n: {"text": n.text, "revision": n.revision, "updated_at": n.updated_at}  # noqa: E731
    if current is not None and current.text == text:
        return view(current), False
    if current is None and base_revision != 0:
        raise _stale(code, None)
    if current is not None and current.revision != base_revision:
        raise _stale(code, view(current))
    if current is None:
        current = Note(attempt_id=attempt.id, evidence_item_id=item.id, text=text, revision=1, updated_at=utcnow())
        s.add(current)
    else:
        updated = s.execute(update(Note).where(Note.id == current.id, Note.revision == base_revision)
                            .values(text=text, revision=base_revision + 1, updated_at=utcnow()))
        if updated.rowcount != 1:
            raise _stale(code, None)
        s.refresh(current)
    s.flush()
    _event(s, attempt.id, "NOTE_SAVED", code, {"revision": current.revision, "length": len(text)})
    _touch(s, attempt)
    return view(current), True


# ---- candidate-facing reads -----------------------------------------------------------------------------------
def messages_view(s: Session, attempt: Attempt) -> list[dict[str, Any]]:
    """Option order is shuffled per attempt (seeded by the attempt id), so position never hints at the key."""
    out = []
    for m in s.scalars(select(StakeholderMessage).where(StakeholderMessage.scenario_version_id == attempt.scenario_version_id)
                       .order_by(StakeholderMessage.sort_order)):
        fields = [{"name": f["name"], "prompt": f["prompt"],
                   "options": sorted(f["options"], key=lambda o: hashlib.sha256(f"{attempt.id}:{o['id']}".encode()).hexdigest())}
                  for f in m.options["fields"]]
        out.append({"code": m.code, "sender": m.sender, "role": m.role, "subject": m.subject, "body": m.body,
                    "sent_at": m.sent_at, "fields": fields})
    return out


def review(s: Session, attempt: Attempt) -> dict[str, Any]:
    if attempt.status == "IN_PROGRESS" and not s.scalar(select(ActionEvent.id).where(
            ActionEvent.attempt_id == attempt.id, ActionEvent.type == "REVIEW_VIEWED")):
        _event(s, attempt.id, "REVIEW_VIEWED")
    decisions, responses = _records(s, attempt)
    missing = completeness(s, attempt, decisions, responses)
    notice = ("Everything is answered. Submitting is final." if not missing else
              "Some items are unanswered. You may submit anyway; unanswered items score zero. Submitting is final.")
    return {"status": attempt.status, "ready_to_submit": not missing, "missing": missing, "notice": notice}


# ---- finalisation ---------------------------------------------------------------------------------------------
def snapshot_of(attempt: Attempt, sv: ScenarioVersion, rv: RubricVersion, decisions: dict[str, Decision],
                responses: dict[str, Response], missing: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "scenario": f"{sv.key}@{sv.version}", "rubric": f"{rv.definition['key']}@{rv.version}",
        "decisions": {c: d.payload for c, d in sorted(decisions.items())},
        "responses": {c: {"choices": r.choices, "draft_text": r.draft_text, "status": r.status} for c, r in sorted(responses.items())},
        "revisions": {"decisions": {c: d.revision for c, d in sorted(decisions.items())},
                      "responses": {c: r.revision for c, r in sorted(responses.items())}},
        "unanswered": missing,
    }


def submit(s: Session, attempt: Attempt, confirm_incomplete: bool) -> Result:
    """Atomic, idempotent finalisation. The caller's transaction is BEGIN IMMEDIATE, so a concurrent save or submit
    waits, then observes either no result (and the old state) or the finished result. Any failure rolls back all of it."""
    existing = s.scalar(select(Result).where(Result.attempt_id == attempt.id))
    if existing is not None:
        return existing
    require_open(attempt)
    decisions, responses = _records(s, attempt)
    missing = completeness(s, attempt, decisions, responses)
    if missing and not confirm_incomplete:
        raise ApiError(409, "INCOMPLETE_CONFIRMATION_REQUIRED",
                       "Some items are unanswered. Confirm to submit anyway; unanswered items score zero.", missing=missing)
    sv, rv = s.get(ScenarioVersion, attempt.scenario_version_id), s.get(RubricVersion, attempt.rubric_version_id)
    snapshot = snapshot_of(attempt, sv, rv, decisions, responses, missing)
    scored = score(rv.definition, snapshot)
    result = Result(attempt_id=attempt.id, rubric_version_id=rv.id, engine_version=ENGINE_VERSION, total=scored["total"],
                    skill_scores=scored["skills"], criteria=scored["criteria"], feedback=scored["feedback"],
                    state_snapshot=snapshot, snapshot_sha256=canonical_hash(snapshot), finalized_at=utcnow())
    s.add(result)
    s.flush()
    _event(s, attempt.id, "SUBMITTED", None, {"total": result.total})
    now = utcnow()
    flipped = s.execute(update(Attempt).where(Attempt.id == attempt.id, Attempt.status == "IN_PROGRESS")
                        .values(status="SUBMITTED", submitted_at=now, updated_at=now))
    if flipped.rowcount != 1:
        raise ApiError(409, "ATTEMPT_SUBMITTED", "This attempt was submitted concurrently.")
    return result


def result_view(s: Session, attempt: Attempt) -> dict[str, Any]:
    result = s.scalar(select(Result).where(Result.attempt_id == attempt.id))
    if result is None:
        raise ApiError(404, "RESULT_NOT_READY", "No result yet: the attempt has not been submitted.")
    rv = s.get(RubricVersion, result.rubric_version_id)
    return {
        "attempt_id": attempt.id, "rubric": f"{rv.definition['key']}@{rv.version}", "provisional": rv.provisional,
        "engine_version": result.engine_version, "total": result.total, "max_total": rv.definition["max_total"],
        "skills": result.skill_scores, "criteria": result.criteria, "feedback": result.feedback,
        "unanswered": result.state_snapshot["unanswered"], "snapshot_sha256": result.snapshot_sha256,
        "finalized_at": result.finalized_at,
    }
