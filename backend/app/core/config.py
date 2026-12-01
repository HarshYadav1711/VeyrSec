from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """All runtime configuration. Environment variables use the VEYRSEC_ prefix."""

    model_config = SettingsConfigDict(env_prefix="VEYRSEC_", env_file=".env", extra="ignore")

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


@lru_cache
def get_settings() -> Settings:
    return Settings()
