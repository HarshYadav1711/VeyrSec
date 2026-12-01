from functools import lru_cache
from pathlib import Path

from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """All runtime configuration. Environment variables use the VEYRSEC_ prefix."""

    model_config = SettingsConfigDict(env_prefix="VEYRSEC_", env_file=".env", extra="ignore", env_ignore_empty=True)  # Compose passes unset vars as ""

    database_url: str = f"sqlite:///{(REPO_ROOT / 'backend' / 'data' / 'veyrsec.db').as_posix()}"
    scenarios_dir: Path = REPO_ROOT / "scenarios"
    # None = the Secure flag follows the request scheme (https, or X-Forwarded-Proto: https).
    cookie_secure: bool | None = None
    cookie_max_age_seconds: int = 7 * 24 * 3600
    # Extra browser origins allowed on mutating routes (the request's own origin is always allowed).
    allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"])
    max_body_bytes: int = 64 * 1024
    attempts_per_ip_per_hour: int = 60
    sqlite_busy_timeout_ms: int = 5000
    write_requests_per_minute: int = 240  # per ownership cookie; autosave peaks far below this
    # Name of a request header that the edge reverse proxy OVERWRITES with the real client address (Nginx:
    # `proxy_set_header X-Real-IP $remote_addr;`), e.g. "x-real-ip". None = use the TCP peer. Measured in Phase 04: the Next
    # rewrite passes client headers through untouched and adds nothing, so X-Forwarded-For alone is never trustworthy.
    # Set this only when the web and API ports are reachable solely through that proxy.
    client_ip_header: str | None = None
    environment: Literal["development", "production"] = "development"

    @model_validator(mode="after")
    def _production_requires_explicit_safe_config(self) -> "Settings":
        if self.environment == "production":
            problems = []
            if self.cookie_secure is not True:
                problems.append("VEYRSEC_COOKIE_SECURE must be true")
            if not self.allowed_origins or any(not o.startswith("https://") for o in self.allowed_origins):
                problems.append("VEYRSEC_ALLOWED_ORIGINS must list the public https:// origin(s) only")
            if problems:
                raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
