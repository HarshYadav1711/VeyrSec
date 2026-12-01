import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import DatabaseError

from app.core.config import Settings
from app.core.security import COOKIE_NAME, hash_token
from app.db.models import ActionEvent, Attempt, Decision, Result, RubricVersion
from app.db.session import Database
from app.main import create_app
from app.scenarios.loader import canonical_hash
from app.scoring.engine import score
from tests.conftest import FIXTURES, Api, evidence_used, submission


def raw(settings: Settings) -> Database:
    return Database(settings.database_url)  # an independent connection pool on the same file


def count(settings: Settings, model, **where) -> int:
    with raw(settings).read() as s:
        return s.scalar(select(func.count()).select_from(model).filter_by(**where))


def err(r) -> str:
    return r.json()["error"]["code"]


# ---- lifecycle ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", ["excellent", "partial", "wrong", "incomplete", "a1e_omitted"])
def test_complete_lifecycle_matches_expected_scores(app, settings, name):
    sub = submission(name)
    a = Api(app)
    a.start()
    a.play(sub)
    r = a.submit(sub["confirm_incomplete"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert {"A": body["skills"][0]["score"], "B": body["skills"][1]["score"], "C": body["skills"][2]["score"], "total": body["total"]} == sub["expected"]
    assert a.c.get(a.url("/result")).json() == body  # retrieval returns the persisted result
    # replay: the pure engine over the stored snapshot reproduces the stored result exactly
    with raw(settings).read() as s:
        row = s.scalar(select(Result).where(Result.attempt_id == a.id))
        assert row.snapshot_sha256 == canonical_hash(row.state_snapshot)
        replay = score(s.get(RubricVersion, row.rubric_version_id).definition, row.state_snapshot)
        assert (replay["total"], replay["skills"], replay["criteria"], replay["feedback"]) == (row.total, row.skill_scores, row.criteria, row.feedback)
    if name == "incomplete":
        assert {m["code"] for m in body["unanswered"]} >= {"F3", "F4", "CASE", "M1", "M2", "M3"}


def test_incomplete_needs_confirmation_and_changes_nothing(app, settings):
    sub = submission("incomplete")
    a = Api(app)
    a.start()
    a.play(sub)
    r = a.submit(False)
    assert r.status_code == 409 and err(r) == "INCOMPLETE_CONFIRMATION_REQUIRED"
    assert {m["code"] for m in r.json()["error"]["missing"]} >= {"F3", "CASE", "M1"}
    assert a.c.get(a.url("")).json()["status"] == "IN_PROGRESS" and count(settings, Result) == 0
    assert a.c.get(a.url("/result")).status_code == 404 and err(a.c.get(a.url("/result"))) == "RESULT_NOT_READY"


def test_contradictory_saves_are_rejected_and_change_nothing(api, settings):
    sub = submission("excellent")
    api.play(sub)
    before = api.c.get(api.url("")).json()["decisions"]["CASE"]
    bad = {**sub["decisions"]["CASE"], "actions": ["ACT-01", "ACT-05"]}
    r = api.decide("CASE", bad, before["revision"])
    assert r.status_code == 422 and err(r) == "CONTRADICTORY_DECISION"
    bad2 = {**sub["decisions"]["CASE"], "escalate_to": ["SEC_LEAD"]}  # REFER_TO_COMPLIANCE without COMPLIANCE
    assert api.decide("CASE", bad2, before["revision"]).status_code == 422
    assert api.c.get(api.url("")).json()["decisions"]["CASE"] == before
    assert api.submit().json()["total"] == 100


def test_notify_now_is_a_wrong_choice_not_a_contradiction(api):
    payload = {**submission("excellent")["decisions"]["CASE"], "external_notification": "NOTIFY_NOW"}
    api.open(*evidence_used({"CASE": payload}))
    assert api.decide("CASE", payload).status_code == 200


def test_duplicate_actions_are_idempotent(app, settings):
    sub = submission("excellent")
    a = Api(app)
    a.start()
    a.open(*evidence_used(sub["decisions"]))
    for code, payload in sub["decisions"].items():
        revs = [a.decide(code, payload, 0 if i == 0 else 1).json()["revision"] for i in range(3)]
        assert revs == [1, 1, 1]
    for code, choices in sub["responses"].items():
        assert [a.respond(code, choices, FIXTURES["reply"], "READY", 0 if i == 0 else 1).json()["revision"] for i in range(3)] == [1, 1, 1]
    events_before = count(settings, ActionEvent, attempt_id=a.id)
    for code, payload in sub["decisions"].items():
        a.decide(code, payload, 1)
    assert count(settings, ActionEvent, attempt_id=a.id) == events_before
    results = [a.submit() for _ in range(3)]
    assert {json.dumps(r.json(), sort_keys=True) for r in results} == {json.dumps(results[0].json(), sort_keys=True)}
    assert [r.json()["total"] for r in results] == [100] * 3
    assert count(settings, Result, attempt_id=a.id) == 1 and count(settings, ActionEvent, attempt_id=a.id, type="SUBMITTED") == 1


def test_revised_decision_is_scored_on_last_state_and_journal_keeps_both(app, settings):
    sub = submission("excellent")
    a = Api(app)
    a.start()
    a.play({**sub, "decisions": {**sub["decisions"], "F1": {**sub["decisions"]["F1"], "classification": "CONFIRMED"}}})
    assert a.decide("F1", sub["decisions"]["F1"], 1).json()["revision"] == 2
    assert a.submit().json()["total"] == 100
    with raw(settings).read() as s:
        saved = [e.detail["payload"]["classification"] for e in s.scalars(select(ActionEvent).where(
            ActionEvent.attempt_id == a.id, ActionEvent.type == "DECISION_SAVED", ActionEvent.ref_code == "F1").order_by(ActionEvent.seq))]
    assert saved == ["CONFIRMED", "SUSPECTED"]


def test_resume_and_new_attempt_rules(app):
    a = Api(app)
    first = a.start()
    again = a.c.post("/api/attempts")
    assert again.status_code == 200 and again.json()["id"] == first  # resumes instead of orphaning
    assert a.c.get("/api/attempts/current").json()["id"] == first
    a.play(submission("excellent"))
    a.submit()
    second = a.c.post("/api/attempts")
    assert second.status_code == 201 and second.json()["id"] != first
    assert a.c.get("/api/attempts/current").json()["id"] == second.json()["id"]
    assert Api(app).c.get("/api/attempts/current").status_code == 401


# ---- validation and references --------------------------------------------------------------------------------
def test_manipulated_requests_are_rejected_without_mutation(app, settings):
    sub = submission("excellent")
    a, other = Api(app), Api(app)
    a.start(), other.start()
    a.open("EV-001")
    good = sub["decisions"]["F1"] | {"evidence": ["EV-001"]}
    state = lambda: a.c.get(a.url("")).json()  # noqa: E731
    base = state()
    assert a.decide("F1", good | {"score": 100}).status_code == 422  # client-supplied score
    assert a.c.put(a.url("/decisions/F1"), json={"payload": good, "base_revision": 0, "score": 100}).status_code == 422
    r = a.decide("F1", good | {"evidence": ["EV-099"]})
    assert r.status_code == 422 and err(r) == "UNKNOWN_EVIDENCE"
    r = a.decide("F1", good | {"evidence": ["EV-004"]})  # exists, but not opened
    assert r.status_code == 422 and err(r) == "EVIDENCE_NOT_OPENED"
    assert a.c.put(other.url("/decisions/F1"), json={"payload": good, "base_revision": 0}).status_code == 404  # someone else's id
    assert other.c.put(a.url("/decisions/F1"), json={"payload": good, "base_revision": 0}).status_code == 404
    assert state() == base and count(settings, Decision) == 0


def test_cross_scenario_references_are_rejected(app, settings):
    """A second scenario version exists in the DB; an attempt pinned to 1.0.0 cannot reach its findings or evidence."""
    a = Api(app)
    a.start()
    db = raw(settings)
    with db.write() as s:
        s.execute(text("INSERT INTO scenario_versions (id, key, version, content_hash, meta) VALUES (99,'other','0.9.0','x','{}')"))
        s.execute(text("INSERT INTO evidence_items (scenario_version_id, code, type, title, source, format, content, sort_order) "
                       "VALUES (99,'EV-050','log','other','other','text','other',0)"))
        s.execute(text("INSERT INTO findings (scenario_version_id, code, title, prompt, field_schema, sort_order) VALUES (99,'F9','t','p','{\"fields\":[]}',0)"))
    assert a.decide("F9", {}).status_code == 404 and err(a.decide("F9", {})) == "UNKNOWN_FINDING"
    assert a.c.get(a.url("/evidence/EV-050")).status_code == 404
    a.open("EV-001")
    r = a.decide("F1", submission("excellent")["decisions"]["F1"] | {"evidence": ["EV-050"]})
    assert r.status_code == 422 and err(r) == "UNKNOWN_EVIDENCE"
    assert a.respond("M9", {}).status_code == 404


def test_malformed_input(api):
    ok = submission("excellent")["decisions"]["F1"] | {"evidence": []}
    api.open("EV-001")
    cases = [
        {"payload": ok | {"classification": "MAYBE"}, "base_revision": 0},
        {"payload": ok | {"evidence": ["EV-001"] * 2 + [f"EV-00{i}" for i in range(2, 7)]}, "base_revision": 0},
        {"payload": ok | {"evidence": ["ev-1"]}, "base_revision": 0},
        {"payload": ok | {"evidence": "EV-001"}, "base_revision": 0},
        {"payload": ok | {"rationale": "x" * 2001}, "base_revision": 0},
        {"payload": {k: v for k, v in ok.items() if k != "classification"}, "base_revision": 0},
        {"payload": ok | {"classification": 3}, "base_revision": 0},
        {"payload": ok, "base_revision": -1},
        {"payload": ok, "base_revision": "0"},
        {"payload": "not-an-object", "base_revision": 0},
        {"base_revision": 0},
        [],
    ]
    for body in cases:
        r = api.c.put(api.url("/decisions/F1"), json=body)
        assert r.status_code == 422 and err(r) == "VALIDATION_ERROR", body
    assert api.c.put(api.url("/decisions/F1"), content=b"{broken", headers={"content-type": "application/json"}).status_code == 422
    seven = ok | {"evidence": [f"EV-00{i}" for i in range(1, 7)]}
    assert err(api.decide("F1", seven)) == "VALIDATION_ERROR"
    r = api.respond("M1", {"m1_facts": "m1_facts.99"})
    assert r.status_code == 422 and err(r) == "INVALID_CHOICE"
    assert err(api.respond("M1", {"bogus": "x"})) == "INVALID_CHOICE"
    r = api.respond("M1", {"m1_facts": "m1_facts.2"}, "short", "READY")
    assert r.status_code == 422 and err(r) == "RESPONSE_NOT_READY"
    assert api.c.put(api.url("/notes/EV-001"), json={"text": "x" * 2001, "base_revision": 0}).status_code == 422
    assert api.c.post(api.url("/submit"), json={"confirm_incomplete": "maybe"}).status_code == 422
    assert api.c.get("/api/nope").json()["error"]["code"] == "NOT_FOUND"


def test_oversize_bodies_are_rejected(api):
    big = {"payload": {"rationale": "x" * 70_000}, "base_revision": 0}
    r = api.c.put(api.url("/decisions/F1"), json=big)
    assert r.status_code == 413 and err(r) == "PAYLOAD_TOO_LARGE"
    chunked = api.c.put(api.url("/decisions/F1"), content=(b"x" * 1024 for _ in range(100)), headers={"content-type": "application/json"})
    assert chunked.status_code == 413


def test_stale_revisions(api):
    sub = submission("excellent")
    api.open("EV-001", "EV-004")
    f1 = sub["decisions"]["F1"]
    assert api.decide("F1", f1, 0).json()["revision"] == 1
    changed = f1 | {"classification": "CONFIRMED"}
    stale = api.decide("F1", changed, 0)  # a second tab still holding revision 0
    assert stale.status_code == 409 and err(stale) == "STALE_REVISION"
    assert stale.json()["error"]["current"]["revision"] == 1 and stale.json()["error"]["current"]["payload"]["classification"] == "SUSPECTED"
    assert api.decide("F1", changed, 7).status_code == 409
    assert api.decide("F1", f1, 0).status_code == 200  # stale but identical to the server copy: safe retry, no bump
    assert api.decide("F1", changed, 1).json()["revision"] == 2
    assert api.decide("F2", sub["decisions"]["F2"] | {"evidence": []}, 3).status_code == 409  # revision for a row that does not exist
    note = lambda t, rev: api.c.put(api.url("/notes/EV-001"), json={"text": t, "base_revision": rev})  # noqa: E731
    assert note("a", 0).json()["revision"] == 1 and note("b", 0).status_code == 409 and note("b", 1).json()["revision"] == 2
    resp = lambda ch, rev: api.respond("M3", ch, "", "DRAFT", rev)  # noqa: E731
    assert resp({"m3_cont": "m3_cont.4"}, 0).status_code == 200 and resp({"m3_cont": "m3_cont.2"}, 0).status_code == 409


def test_evidence_open_is_journaled_once_and_notes_need_opened_evidence(api, settings):
    assert api.c.put(api.url("/notes/EV-003"), json={"text": "n", "base_revision": 0}).status_code == 422
    api.open("EV-003", "EV-003", "EV-003")
    assert count(settings, ActionEvent, attempt_id=api.id, type="EVIDENCE_OPENED") == 1
    assert api.c.put(api.url("/notes/EV-003"), json={"text": "n", "base_revision": 0}).status_code == 200
    listing = {e["code"]: e["opened"] for e in api.c.get(api.url("/evidence")).json()}
    assert listing["EV-003"] is True and listing["EV-001"] is False and len(listing) == 10
    assert api.c.get(api.url("/evidence/EV-404")).status_code == 404


def test_review_reports_gaps_and_is_journaled_once(api, settings):
    first = api.c.get(api.url("/review")).json()
    assert first["ready_to_submit"] is False and {m["kind"] for m in first["missing"]} == {"decision", "response_choices", "response_reply"}
    api.c.get(api.url("/review"))
    assert count(settings, ActionEvent, attempt_id=api.id, type="REVIEW_VIEWED") == 1
    api.play(submission("excellent"))
    assert api.c.get(api.url("/review")).json()["ready_to_submit"] is True


# ---- finalisation ---------------------------------------------------------------------------------------------
def test_submitted_attempt_is_immutable_via_api_and_database(app, settings):
    a = Api(app)
    a.start()
    sub = submission("excellent")
    a.play(sub)
    assert a.c.put(a.url("/notes/EV-001"), json={"text": "kept", "base_revision": 0}).status_code == 200
    a.submit()
    events = count(settings, ActionEvent, attempt_id=a.id)
    for r in (a.decide("F1", sub["decisions"]["F1"] | {"classification": "BENIGN"}, 1),
              a.respond("M1", sub["responses"]["M1"], "changed text of the reply", "READY", 1),
              a.c.put(a.url("/notes/EV-001"), json={"text": "late", "base_revision": 0})):
        assert r.status_code == 409 and err(r) == "ATTEMPT_SUBMITTED"
    assert a.c.get(a.url("/evidence/EV-001")).status_code == 200 and count(settings, ActionEvent, attempt_id=a.id) == events
    db = raw(settings)
    for sql in ("UPDATE decisions SET revision = 9", "DELETE FROM decisions", "UPDATE responses SET status='DRAFT'", "DELETE FROM notes",
                "INSERT INTO action_events (attempt_id, seq, type, detail) SELECT id, 99, 'NOTE_SAVED', '{}' FROM attempts",
                "UPDATE results SET total = 0", "DELETE FROM results", "UPDATE attempts SET status='IN_PROGRESS', submitted_at=NULL",
                "DELETE FROM attempts", "DELETE FROM evidence_links"):
        with pytest.raises(DatabaseError, match="attempt_submitted|result_immutable"), db.write() as s:
            s.execute(text(sql))
    with pytest.raises(DatabaseError), db.write() as s:  # a second result row for the same attempt
        s.execute(text("INSERT INTO results (attempt_id, rubric_version_id, engine_version, total, skill_scores, criteria, feedback, state_snapshot, snapshot_sha256) "
                       "SELECT attempt_id, rubric_version_id, engine_version, total, skill_scores, criteria, feedback, state_snapshot, snapshot_sha256 FROM results"))
    assert a.c.get(a.url("/result")).json()["total"] == 100


# ---- ownership, cookies, origin, leakage ---------------------------------------------------------------------
def test_ownership_isolation_between_independent_sessions(app, settings):
    a, b = Api(app), Api(app)
    a.start(), b.start()
    a.play(submission("excellent"))
    endpoints = [("GET", ""), ("GET", "/evidence"), ("GET", "/evidence/EV-001"), ("GET", "/messages"), ("GET", "/review"), ("GET", "/result"),
                 ("POST", "/submit")]
    for method, tail in endpoints:
        r = b.c.request(method, a.url(tail), json={} if method == "POST" else None)
        assert r.status_code == 404 and err(r) == "NOT_FOUND", (method, tail)
    assert b.c.put(a.url("/responses/M1"), json={"choices": {}, "base_revision": 0}).status_code == 404
    assert b.c.get("/api/attempts/current").json()["id"] == b.id
    assert a.c.get(a.url("")).json()["status"] == "IN_PROGRESS" and count(settings, Result) == 0
    anon = TestClient(app)
    assert anon.get(a.url("")).status_code == 401 and anon.post(a.url("/submit"), json={}).status_code == 401
    forged = TestClient(app, cookies={COOKIE_NAME: "x" * 43})
    assert forged.get(a.url("")).status_code == 404 and forged.get("/api/attempts/current").status_code == 404
    assert b.c.get("/api/attempts/not-a-uuid").status_code == 404


def test_cookie_is_httponly_samesite_hashed_and_secure_on_https(app, settings):
    r = TestClient(app).post("/api/attempts")
    header = r.headers["set-cookie"].lower()
    assert "httponly" in header and "samesite=lax" in header and "path=/api" in header and "secure" not in header
    token = r.cookies.get(COOKIE_NAME)
    assert len(token) >= 43
    with raw(settings).read() as s:
        stored = s.scalar(select(Attempt.owner_token_hash).where(Attempt.id == r.json()["id"]))
        dump = json.dumps([str(x) for x in s.execute(text("SELECT * FROM attempts")).all()])
    assert stored == hash_token(token) and token not in dump
    assert "secure" in TestClient(app, base_url="https://testserver").post("/api/attempts").headers["set-cookie"].lower()
    # a client-supplied X-Forwarded-Proto must not decide the Secure flag
    assert "secure" not in TestClient(app).post("/api/attempts", headers={"x-forwarded-proto": "https"}).headers["set-cookie"].lower()


def test_cookie_secure_can_be_forced(tmp_path):
    forced = create_app(Settings(database_url=f"sqlite:///{(tmp_path / 'f.db').as_posix()}", cookie_secure=True))
    with TestClient(forced) as c:
        assert "secure" in c.post("/api/attempts").headers["set-cookie"].lower()


def test_csrf_origin_protection(api):
    url, body = api.url("/decisions/F1"), {"payload": {}, "base_revision": 0}
    for headers in ({"origin": "https://evil.example"}, {"origin": "null"}, {"sec-fetch-site": "cross-site"}):
        assert api.c.put(url, json=body, headers=headers).status_code == 403
        assert api.c.post("/api/attempts", headers=headers).status_code == 403
        assert api.c.post(api.url("/submit"), json={}, headers=headers).status_code == 403
    assert err(api.c.post(api.url("/submit"), json={}, headers={"origin": "https://evil.example"})) == "BAD_ORIGIN"
    for headers in ({"origin": "http://testserver"}, {"origin": "http://localhost:3000"}, {"sec-fetch-site": "same-origin"}, {}):
        assert api.c.put(url, json=body, headers=headers).status_code != 403
    r = api.c.put(url, content="payload=1", headers={"content-type": "text/plain"})  # simple cross-site form types
    assert r.status_code == 415
    assert api.c.get(api.url(""), headers={"origin": "https://evil.example"}).status_code == 200  # reads carry no side effects
    assert "access-control-allow-origin" not in api.c.get(api.url(""), headers={"origin": "https://evil.example"}).headers


def test_no_answer_key_before_submission(app):
    a, b = Api(app), Api(app)
    a.start(), b.start()
    a.play(submission("partial"))
    forbidden_keys = {"score", "total", "points", "rule", "rules", "tiers", "required", "extra", "explain", "hint", "expected", "outcome", "criteria", "atoms", "band"}
    forbidden_text = ("set_match", "\"points\"", "A1.c", "tiers", "explain", "ASSESSMENT", "Strong", "Needs focus")

    def walk(node, bag):  # noqa: ANN001, ANN202
        if isinstance(node, dict):
            for k, v in node.items():
                bag.add(k)
                walk(v, bag)
        elif isinstance(node, list):
            for v in node:
                walk(v, bag)

    pages = [a.c.get("/api/scenarios/glass-ledger"), a.c.get(a.url("")), a.c.get(a.url("/evidence")), a.c.get(a.url("/evidence/EV-001")),
             a.c.get(a.url("/messages")), a.c.get(a.url("/review")), a.c.get("/api/attempts/current"),
             a.decide("F1", submission("partial")["decisions"]["F1"], 1), a.respond("M1", submission("partial")["responses"]["M1"], "reply text long enough", "READY", 1)]
    for r in pages:
        assert r.status_code in (200, 409), r.text
        keys: set = set()
        walk(r.json(), keys)
        assert not keys & forbidden_keys, (r.request.url, keys & forbidden_keys)
        assert not any(t in r.text for t in forbidden_text), r.request.url
    assert err(a.c.get(a.url("/result"))) == "RESULT_NOT_READY"
    # option order is shuffled per attempt and not correlated with the key
    order = lambda api: [[o["id"] for o in f["options"]] for m in api.c.get(api.url("/messages")).json() for f in m["fields"]]  # noqa: E731
    assert order(a) != order(b)
    stars = FIXTURES["submissions"]["excellent"]["responses"]
    first = [o[0] for o in order(a)]
    assert sum(f in {v for ch in stars.values() for v in ch.values()} for f in first) < len(first)
    # the API itself never emits rubric-version internals: only the version label appears
    assert a.c.get(a.url("")).json()["rubric"] == "glass-ledger-rubric@1.0.0"


def test_rate_limit_on_attempt_creation(tmp_path):
    limited = create_app(Settings(database_url=f"sqlite:///{(tmp_path / 'r.db').as_posix()}", attempts_per_ip_per_hour=2))
    with TestClient(limited):
        statuses = [TestClient(limited).post("/api/attempts").status_code for _ in range(3)]
    assert statuses == [201, 201, 429]


def test_health_endpoints(app):
    c = TestClient(app)
    assert c.get("/api/health").json() == {"status": "ok"}
    assert c.get("/api/health/ready").json()["status"] == "ready"


def test_new_scenario_version_leaves_old_attempts_pinned_and_reproducible(settings, monkeypatch):
    """Attempt created while only 1.0.0 is published; then 1.0.1 ships. The old attempt keeps its content and result."""
    monkeypatch.setattr("app.scenarios.loader.SCENARIO_VERSIONS", ("1.0.0",))
    with TestClient(create_app(settings)):
        pass
    old_app = create_app(settings)
    with TestClient(old_app):
        old = Api(old_app)
        old.start()
        old.play(submission("partial"))
        assert old.submit(True).status_code == 200
        before = old.c.get(old.url("/result")).json()
        old_cookies = old.c.cookies
    monkeypatch.setattr("app.scenarios.loader.SCENARIO_VERSIONS", ("1.0.0", "1.0.1"))
    new_app = create_app(settings)
    with TestClient(new_app):
        same = Api(new_app)
        same.id, _ = old.id, same.c.cookies.update(old_cookies)
        assert same.c.get(same.url("")).json()["scenario"] == "glass-ledger@1.0.0"
        assert same.c.get(same.url("/result")).json() == before  # historical result unchanged
        assert any("Reimage the laptop." == o["label"] for m in same.c.get(same.url("/messages")).json()
                   for f in m["fields"] for o in f["options"])  # still sees the 1.0.0 wording
        fresh = Api(new_app)
        fresh.start()
        assert fresh.c.get(fresh.url("")).json()["scenario"] == "glass-ledger@1.0.1"
        labels = [o["label"] for m in fresh.c.get(fresh.url("/messages")).json() for f in m["fields"] for o in f["options"]]
        assert "Reimage the laptop." not in labels and len(labels) == 32
        fresh.play(submission("excellent"))
        assert fresh.submit().json()["total"] == 100
