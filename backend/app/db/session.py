"""Engines and transaction helpers.

SQLite is driven in manual-transaction mode (pysqlite `isolation_level=None`) so we control BEGIN exactly:
  * read engine  -> `BEGIN` (deferred): readers never block in WAL mode.
  * write engine -> `BEGIN IMMEDIATE`: the write lock is taken before any read inside the transaction, so
    "read revision, compare, update" can never interleave with another writer. Waiting writers queue on
    `busy_timeout` instead of failing with a lock-upgrade error.
Both engines point at the same file.

PostgreSQL (psycopg 3, TLS from the URL's `sslmode`) has no global write lock, so the same guarantee is rebuilt from a row lock:
write sessions are tagged `info["write"]`, and `services.attempts.owned_attempt` then does `SELECT ... FOR UPDATE` on the
attempt row. All writes to one attempt (saves, evidence opens, review view, submit) therefore serialize exactly like the
SQLite writer queue, in READ COMMITTED (each statement sees what the previous writer committed). SQLite ignores FOR UPDATE.
"""
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import ApiError


def normalize_url(url: str) -> str:
    """Hosting providers hand out `postgres://` or `postgresql://`; pick the installed psycopg 3 driver explicitly."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url.removeprefix(prefix)
    return url


def make_engine(url: str, *, immediate: bool, busy_timeout_ms: int) -> Engine:
    url = normalize_url(url)
    if not url.startswith("sqlite"):
        # Small pool (one worker); recycle before serverless Postgres idles a connection out; fail a blocked lock fast.
        engine = create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=2, pool_recycle=240,
                               connect_args={"connect_timeout": 30})  # 30 s: a Neon compute waking from scale-to-zero

        @event.listens_for(engine, "connect")
        def _pg_connect(dbapi_conn, _record):  # noqa: ANN001
            dbapi_conn.autocommit = True  # SET outside a transaction; SQLAlchemy resets autocommit itself
            with dbapi_conn.cursor() as cur:
                cur.execute("SET TIME ZONE 'UTC'")  # stored timestamps are naive UTC
                cur.execute(f"SET lock_timeout = {int(busy_timeout_ms)}")
            dbapi_conn.autocommit = False

        return engine
    engine = create_engine(url, connect_args={"timeout": busy_timeout_ms / 1000, "check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_conn, _record):  # noqa: ANN001
        dbapi_conn.isolation_level = None
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute(f"PRAGMA busy_timeout={int(busy_timeout_ms)}")
        cur.execute("PRAGMA synchronous=NORMAL")  # safe with WAL; fsync at checkpoint, not every commit
        cur.close()

    @event.listens_for(engine, "begin")
    def _on_begin(conn):  # noqa: ANN001
        conn.exec_driver_sql("BEGIN IMMEDIATE" if immediate else "BEGIN")

    return engine


class Database:
    def __init__(self, url: str, busy_timeout_ms: int = 5000):
        url = normalize_url(url)
        self.url = url
        self.read_engine = make_engine(url, immediate=False, busy_timeout_ms=busy_timeout_ms)
        self.write_engine = make_engine(url, immediate=True, busy_timeout_ms=busy_timeout_ms)
        self._read = sessionmaker(self.read_engine, expire_on_commit=False)
        self._write = sessionmaker(self.write_engine, expire_on_commit=False)

    @contextmanager
    def read(self) -> Iterator[Session]:
        with self._read() as session:
            yield session

    @contextmanager
    def write(self) -> Iterator[Session]:
        """One atomic write transaction: commit on success, roll everything back on any exception."""
        session = self._write()
        session.info["write"] = True
        try:
            session.connection()  # acquires the write lock now (BEGIN IMMEDIATE)
            yield session
            session.commit()
        except OperationalError as exc:
            session.rollback()
            if any(w in str(exc).lower() for w in ("locked", "busy", "lock timeout", "deadlock")):
                raise ApiError(503, "DATABASE_BUSY", "The database is busy; retry shortly.") from exc
            raise
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    @contextmanager
    def startup_lock(self) -> Iterator[None]:
        """Migrate + seed are idempotent but must not interleave: a Render redeploy briefly overlaps old and new instances.
        PostgreSQL: a session advisory lock on a dedicated connection. SQLite: BEGIN IMMEDIATE already serializes."""
        if self.write_engine.dialect.name != "postgresql":
            yield
            return
        with self.write_engine.connect() as conn:
            raw = conn.connection.dbapi_connection
            raw.autocommit = True
            raw.execute("SELECT pg_advisory_lock(7316401)")
            try:
                yield
            finally:
                raw.execute("SELECT pg_advisory_unlock(7316401)")
                raw.autocommit = False

    def dispose(self) -> None:
        self.read_engine.dispose()
        self.write_engine.dispose()
