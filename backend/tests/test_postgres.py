"""PostgreSQL-specific checks (run with VEYRSEC_TEST_PG_URL set; the shared suite already runs on PostgreSQL in that mode).
Covers what SQLite tests cannot: URL normalisation, triggers, row-lock serialisation, lock timeout -> 503, connection recovery,
restart persistence and migration round trip."""
import threading
import time

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text

from app.core.config import Settings
from app.db.models import Attempt
from app.db.session import Database, normalize_url
from app.main import MIGRATIONS, create_app
from tests.conftest import PG_URL, Api, submission


def test_url_normalisation():
    assert normalize_url("postgres://u:p@h/db?sslmode=require") == "postgresql+psycopg://u:p@h/db?sslmode=require"
    assert normalize_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_url("sqlite:///x.db") == "sqlite:///x.db"


pg = pytest.mark.skipif(not PG_URL, reason="needs VEYRSEC_TEST_PG_URL")


@pg
def test_triggers_installed_and_utc_session(app, settings):
    db = Database(settings.database_url)
    with db.read() as s:
        n = s.scalar(text("SELECT count(*) FROM pg_trigger WHERE NOT tgisinternal"))
        assert n == 8
        assert s.scalar(text("SHOW timezone")) == "UTC"
    db.dispose()


@pg
def test_row_lock_serialises_writers_and_lock_timeout_is_503(settings):
    app = create_app(Settings(database_url=settings.database_url, sqlite_busy_timeout_ms=300, attempts_per_ip_per_hour=10_000))
    with TestClient(app):
        a = Api(app)
        a.start()
        a.open("EV-001")
        holder = create_engine(normalize_url(settings.database_url)).connect()  # an independent transaction holding the attempt row
        holder.execute(text("SELECT 1 FROM attempts WHERE id = :i FOR UPDATE"), {"i": a.id})
        t0 = time.monotonic()
        r = a.c.put(a.url("/notes/EV-001"), json={"text": "blocked", "base_revision": 0})
        assert r.status_code == 503 and r.json()["error"]["code"] == "DATABASE_BUSY" and time.monotonic() - t0 < 3
        holder.rollback()
        holder.close()
        assert a.c.put(a.url("/notes/EV-001"), json={"text": "ok", "base_revision": 0}).status_code == 200  # nothing was half-written


@pg
def test_second_writer_waits_for_the_first_and_then_sees_its_commit(app, settings):
    a = Api(app)
    a.start()
    a.open("EV-001")
    eng = create_engine(normalize_url(settings.database_url))
    conn = eng.connect()
    conn.execute(text("SELECT 1 FROM attempts WHERE id = :i FOR UPDATE"), {"i": a.id})
    out = {}
    t = threading.Thread(target=lambda: out.update(r=a.c.put(a.url("/notes/EV-001"), json={"text": "after", "base_revision": 0})))
    t.start()
    time.sleep(0.5)
    assert t.is_alive()  # parked on the row lock, not failing
    conn.execute(text("UPDATE attempts SET updated_at = updated_at WHERE id = :i"), {"i": a.id})
    conn.commit()
    t.join(5)
    assert out["r"].status_code == 200


@pg
def test_pool_recovers_after_connections_are_killed(app, settings):
    a = Api(app)
    a.start()
    killer = create_engine(normalize_url(settings.database_url), isolation_level="AUTOCOMMIT")
    with killer.connect() as c:  # simulates Neon suspending compute / dropping idle connections
        c.execute(text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid()"))
    assert a.c.get(a.url("")).status_code == 200
    a.open("EV-001")


@pg
def test_results_persist_across_application_restart(settings):
    first = create_app(settings)
    with TestClient(first):
        a = Api(first)
        a.start()
        a.play(submission("excellent"))
        body = a.submit().json()
        assert body["total"] == 100
        cookie, attempt_id = a.c.cookies.get("veyrsec_attempt"), a.id
    second = create_app(settings)  # new process-equivalent: migrate + seed run again and must be no-ops
    with TestClient(second) as c:
        c.cookies.set("veyrsec_attempt", cookie, path="/api")
        r = c.get(f"/api/attempts/{attempt_id}/result").json()
        assert r["total"] == 100 and r["snapshot_sha256"] == body["snapshot_sha256"]
        db = Database(settings.database_url)
        with db.read() as s:
            assert s.scalar(text("SELECT count(*) FROM scenario_versions")) == 2 and s.scalar(select(Attempt.status)) == "SUBMITTED"


@pg
def test_migration_downgrade_and_upgrade_round_trip(settings):
    db = Database(settings.database_url)
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    with db.write_engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "base")
        assert conn.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_name = 'attempts'")).scalar() == 0
        assert conn.execute(text("SELECT count(*) FROM pg_proc WHERE proname LIKE 'veyr_%'")).scalar() == 0
        command.upgrade(cfg, "head")
        assert conn.execute(text("SELECT count(*) FROM pg_trigger WHERE NOT tgisinternal")).scalar() == 8
    db.dispose()
