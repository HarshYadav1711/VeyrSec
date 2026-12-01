"""HTTP layer: parse, authorise, open ONE transaction, call the service, serialise. No business rules here."""
import threading
import time
from collections import defaultdict, deque
from typing import Annotated, Any
from urllib.parse import urlparse

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy import select

from app.core.config import Settings
from app.core.errors import ApiError
from app.core.observability import client_ip
from app.core.security import COOKIE_NAME, hash_token, new_token
from app.db.models import EvidenceItem, Finding
from app.db.session import Database
from app.scenarios.loader import check_seed
from app.schemas.api import (
    AttemptState, DecisionIn, DecisionOut, EvidenceDetail, EvidenceMeta, MessageOut, NoteIn, NoteOut, ResponseIn,
    ResponseOut, ResultOut, ReviewOut, ScenarioCard, SubmitIn,
)
from app.services import attempts as svc

router = APIRouter(prefix="/api")
Token = Annotated[str | None, Cookie(alias=COOKIE_NAME)]


def db_of(request: Request) -> Database:
    return request.app.state.db


def settings_of(request: Request) -> Settings:
    return request.app.state.settings


# ---- CSRF / origin protection for every mutating route --------------------------------------------------------
def csrf_guard(request: Request) -> None:
    """Cookie-authenticated writes must come from our own origin. Browsers always send Origin on POST/PUT (and
    Sec-Fetch-Site), so a cross-site page cannot forge one; SameSite=Lax on the cookie is the second layer.
    Non-browser clients send neither header and are allowed (they hold the capability cookie themselves)."""
    origin, fetch_site = request.headers.get("origin"), request.headers.get("sec-fetch-site")
    if origin is not None:
        same_host = urlparse(origin).netloc == request.headers.get("host", "")
        if not same_host and origin not in settings_of(request).allowed_origins:
            raise ApiError(403, "BAD_ORIGIN", "Cross-origin request rejected.")
    elif fetch_site not in (None, "same-origin", "none"):
        raise ApiError(403, "BAD_ORIGIN", "Cross-site request rejected.")
    ctype = request.headers.get("content-type", "")
    if request.headers.get("content-length", "0") != "0" and not ctype.startswith("application/json"):
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Content-Type must be application/json.")
    cfg = settings_of(request)
    cookie = request.cookies.get(COOKIE_NAME)
    key = "w:" + (hash_token(cookie) if cookie else client_ip(request, cfg.client_ip_header))
    request.app.state.limiter.check(key, cfg.write_requests_per_minute, 60)


Guard = Depends(csrf_guard)


class AttemptRateLimiter:
    """Per-process sliding window (attempt creation per client address per hour; writes per ownership cookie per
    minute). Not shared between workers: the deployment is single-worker by design and Nginx limit_req is the edge
    control (Architecture §6). Shortcut: upgrade to a shared store only if more than one worker is ever run."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window: int = 3600) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > 20_000:  # bound memory: drop keys whose newest hit is older than the longest window
                self._hits = defaultdict(deque, {k: v for k, v in self._hits.items() if v and now - v[-1] <= 3600})
            hits = self._hits[key]
            while hits and now - hits[0] > window:
                hits.popleft()
            if len(hits) >= limit:
                raise ApiError(429, "RATE_LIMITED", "Too many requests. Try again shortly.")
            hits.append(now)


def _set_cookie(request: Request, response: Response, token: str) -> None:
    cfg = settings_of(request)
    secure = cfg.cookie_secure  # X-Forwarded-Proto is client-controlled (and Next appends to it): never trusted here
    if secure is None:
        secure = request.url.scheme == "https"
    response.set_cookie(COOKIE_NAME, token, max_age=cfg.cookie_max_age_seconds, httponly=True, samesite="lax",
                        secure=secure, path="/api")


# ---- health ---------------------------------------------------------------------------------------------------
@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
def ready(request: Request, response: Response) -> dict[str, Any]:
    try:
        ok = check_seed(db_of(request), settings_of(request).scenarios_dir)
    except Exception:  # noqa: BLE001 - readiness must never raise
        ok = False
    if not ok:
        response.status_code = 503
    return {"status": "ready" if ok else "not_ready", "database": ok, "seed_hash_verified": ok}


# ---- scenario -------------------------------------------------------------------------------------------------
@router.get("/scenarios/glass-ledger", response_model=ScenarioCard)
def scenario_card(request: Request) -> dict[str, Any]:
    with db_of(request).read() as s:
        sv, rv = svc.current_scenario(s)
        evidence = s.scalars(select(EvidenceItem).where(EvidenceItem.scenario_version_id == sv.id).order_by(EvidenceItem.sort_order))
        findings = s.scalars(select(Finding).where(Finding.scenario_version_id == sv.id).order_by(Finding.sort_order))
        return {
            "key": sv.key, "version": sv.version, "title": sv.meta["title"], "briefing": sv.meta["briefing"],
            "skills": [{k: sk[k] for k in ("key", "name", "max", "description")} for sk in rv.definition["skills"]],
            "evidence": [{"code": e.code, "type": e.type, "title": e.title, "source": e.source, "occurred_at": e.occurred_at}
                         for e in evidence],
            "findings": [{"code": f.code, "title": f.title, "prompt": f.prompt, "fields": f.field_schema["fields"]} for f in findings],
        }


# ---- attempts -------------------------------------------------------------------------------------------------
@router.post("/attempts", response_model=AttemptState, status_code=201, dependencies=[Guard])
def start_attempt(request: Request, response: Response, token: Token = None) -> dict[str, Any]:
    db = db_of(request)
    if token:  # resume instead of orphaning an unfinished attempt (double-click, second tab)
        with db.read() as s:
            latest = svc.latest_attempt(s, token)
            if latest is not None and latest.status == "IN_PROGRESS":
                response.status_code = 200
                return svc.attempt_state(s, latest)
    cfg = settings_of(request)
    request.app.state.limiter.check("a:" + client_ip(request, cfg.client_ip_header), cfg.attempts_per_ip_per_hour)
    token = new_token()
    with db.write() as s:
        attempt = svc.create_attempt(s, token)
    _set_cookie(request, response, token)
    with db.read() as s:
        return svc.attempt_state(s, attempt)


@router.get("/attempts/current", response_model=AttemptState)
def current_attempt(request: Request, token: Token = None) -> dict[str, Any]:
    if not token:
        raise ApiError(401, "NO_SESSION", "No assessment session.")
    with db_of(request).read() as s:
        attempt = svc.latest_attempt(s, token)
        if attempt is None:
            raise ApiError(404, "NOT_FOUND", "No attempt for this session.")
        return svc.attempt_state(s, attempt)


@router.get("/attempts/{attempt_id}", response_model=AttemptState)
def get_attempt(attempt_id: str, request: Request, token: Token = None) -> dict[str, Any]:
    with db_of(request).read() as s:
        return svc.attempt_state(s, svc.owned_attempt(s, attempt_id, token))


# ---- evidence and notes ---------------------------------------------------------------------------------------
@router.get("/attempts/{attempt_id}/evidence", response_model=list[EvidenceMeta])
def evidence_index(attempt_id: str, request: Request, token: Token = None) -> list[dict[str, Any]]:
    with db_of(request).read() as s:
        return svc.evidence_list(s, svc.owned_attempt(s, attempt_id, token))


@router.get("/attempts/{attempt_id}/evidence/{code}", response_model=EvidenceDetail)
def evidence_open(attempt_id: str, code: str, request: Request, token: Token = None) -> dict[str, Any]:
    with db_of(request).write() as s:  # records EVIDENCE_OPENED on first open
        return svc.open_evidence(s, svc.owned_attempt(s, attempt_id, token), code)


@router.put("/attempts/{attempt_id}/notes/{code}", response_model=NoteOut, dependencies=[Guard])
def put_note(attempt_id: str, code: str, body: NoteIn, request: Request, token: Token = None) -> dict[str, Any]:
    with db_of(request).write() as s:
        return svc.save_note(s, svc.owned_attempt(s, attempt_id, token), code, body.text, body.base_revision)[0]


# ---- triage ---------------------------------------------------------------------------------------------------
@router.put("/attempts/{attempt_id}/decisions/{finding_code}", response_model=DecisionOut, dependencies=[Guard])
def put_decision(attempt_id: str, finding_code: str, body: DecisionIn, request: Request, token: Token = None) -> dict[str, Any]:
    with db_of(request).write() as s:
        return svc.save_decision(s, svc.owned_attempt(s, attempt_id, token), finding_code, body.payload, body.base_revision)[0]


# ---- inbox ----------------------------------------------------------------------------------------------------
@router.get("/attempts/{attempt_id}/messages", response_model=list[MessageOut])
def messages(attempt_id: str, request: Request, token: Token = None) -> list[dict[str, Any]]:
    with db_of(request).read() as s:
        return svc.messages_view(s, svc.owned_attempt(s, attempt_id, token))


@router.put("/attempts/{attempt_id}/responses/{message_code}", response_model=ResponseOut, dependencies=[Guard])
def put_response(attempt_id: str, message_code: str, body: ResponseIn, request: Request, token: Token = None) -> dict[str, Any]:
    with db_of(request).write() as s:
        return svc.save_response(s, svc.owned_attempt(s, attempt_id, token), message_code, body.choices, body.draft_text,
                                 body.status, body.base_revision)[0]


# ---- review, submit, result -----------------------------------------------------------------------------------
@router.get("/attempts/{attempt_id}/review", response_model=ReviewOut)
def get_review(attempt_id: str, request: Request, token: Token = None) -> dict[str, Any]:
    with db_of(request).write() as s:  # records REVIEW_VIEWED once
        return svc.review(s, svc.owned_attempt(s, attempt_id, token))


@router.post("/attempts/{attempt_id}/submit", response_model=ResultOut, dependencies=[Guard])
def submit(attempt_id: str, request: Request, body: SubmitIn = SubmitIn(), token: Token = None) -> dict[str, Any]:
    with db_of(request).write() as s:
        attempt = svc.owned_attempt(s, attempt_id, token)
        svc.submit(s, attempt, body.confirm_incomplete)
        s.flush()
        return svc.result_view(s, attempt)


@router.get("/attempts/{attempt_id}/result", response_model=ResultOut)
def get_result(attempt_id: str, request: Request, token: Token = None) -> dict[str, Any]:
    with db_of(request).read() as s:
        return svc.result_view(s, svc.owned_attempt(s, attempt_id, token))
