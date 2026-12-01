import json
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI, Request, Response

from app.api.routes import AttemptRateLimiter, router
from app.core.config import Settings, get_settings
from app.core.errors import error_body, install_error_handlers
from app.core.observability import configure_logging, request_log
from app.db.session import Database
from app.scenarios.loader import seed

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


def run_migrations(db: Database) -> None:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    with db.write_engine.begin() as conn:  # one BEGIN IMMEDIATE: concurrent starters serialize
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")


class BodyLimit:
    """Reject request bodies over the cap, including chunked ones that send no Content-Length.

    FastAPI converts any failure while reading the body into its own 400, so on overflow we flag it and rewrite
    whatever response the app produces into a 413."""

    BODY = json.dumps(error_body("PAYLOAD_TOO_LARGE", "Request body is too large.")).encode()
    HEADERS = [(b"content-type", b"application/json"), (b"content-length", str(len(BODY)).encode())]

    def __init__(self, app, max_bytes: int):  # noqa: ANN001
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope, receive, send):  # noqa: ANN001
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        declared = dict(scope["headers"]).get(b"content-length", b"0")
        if declared.isdigit() and int(declared) > self.max_bytes:
            await send({"type": "http.response.start", "status": 413, "headers": self.HEADERS})
            return await send({"type": "http.response.body", "body": self.BODY})
        received, overflow, replaced = 0, False, False

        async def limited_receive():  # noqa: ANN202
            nonlocal received, overflow
            message = await receive()
            received += len(message.get("body", b"")) if message["type"] == "http.request" else 0
            if received > self.max_bytes:
                overflow = True
                raise ValueError("request body too large")
            return message

        async def rewriting_send(message):  # noqa: ANN001
            nonlocal replaced
            if overflow and message["type"] == "http.response.start":
                message = {"type": "http.response.start", "status": 413, "headers": self.HEADERS}
            elif overflow and message["type"] == "http.response.body":
                if replaced:
                    return  # the original response may arrive in several chunks; ours is a single one
                replaced = True
                message = {"type": "http.response.body", "body": self.BODY}
            await send(message)

        await self.app(scope, limited_receive, rewriting_send)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if settings.database_url.startswith("sqlite:///"):
            Path(settings.database_url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        db = Database(settings.database_url, settings.sqlite_busy_timeout_ms)
        with db.startup_lock():
            run_migrations(db)
            seed(db, settings.scenarios_dir)  # idempotent; refuses to start if published content was edited
        app.state.db = db
        yield
        db.dispose()

    configure_logging()
    dev = settings.environment == "development"  # Swagger UI loads scripts from a CDN: development only
    app = FastAPI(title="VeyrSec API", version="0.1.0", lifespan=lifespan, docs_url="/api/docs" if dev else None,
                  redoc_url=None, openapi_url="/api/openapi.json" if dev else None)
    app.state.settings = settings
    app.state.limiter = AttemptRateLimiter()
    install_error_handlers(app)
    app.include_router(router)

    @app.middleware("http")
    async def api_headers(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.url.path != "/api/docs":  # JSON only: nothing served here should render or be framed
            response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        return response

    app.middleware("http")(request_log)  # registered after api_headers = outermost: times and correlates error responses too

    app.add_middleware(BodyLimit, max_bytes=settings.max_body_bytes)
    return app


app = create_app()  # `uvicorn app.main:app`
