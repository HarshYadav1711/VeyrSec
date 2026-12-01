"""Privacy-conscious request logging: one JSON line per request with method, route template, status, duration and a
correlation id. Never logs bodies, cookies, ownership tokens, query strings or exception messages (SQLAlchemy and
validation messages can embed candidate prose); an exception is reported by class and innermost frame only."""
import json
import logging
import os
import re
import sys
import time
import traceback
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse

from app.core.errors import error_body

log = logging.getLogger("veyrsec")
_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")


def configure_logging() -> None:
    if not log.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = False


def client_ip(request: Request, header: str | None) -> str:
    """TCP peer, unless an edge proxy is configured to overwrite `header` with the real client address."""
    peer = request.client.host if request.client else "unknown"
    forwarded = request.headers.get(header, "").split(",")[-1].strip() if header else ""
    return forwarded or peer


def emit(event: str, **fields: object) -> None:
    log.info(json.dumps({"event": event, **fields}, separators=(",", ":")))


async def request_log(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    incoming = request.headers.get("x-request-id", "")
    rid = incoming if _ID.match(incoming) else uuid.uuid4().hex
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:  # noqa: BLE001 - last line of defence: never leak internals, always correlate
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        emit("unhandled_error", request_id=rid, error=type(exc).__name__, where=f"{os.path.basename(frame.filename)}:{frame.lineno}")
        response = JSONResponse(error_body("INTERNAL_ERROR", "Unexpected server error.", request_id=rid), status_code=500)
    route = request.scope.get("route")
    emit("request", request_id=rid, method=request.method, route=getattr(route, "path", "unmatched"),
         status=response.status_code, ms=round((time.perf_counter() - started) * 1000, 1))
    response.headers["X-Request-ID"] = rid
    return response
