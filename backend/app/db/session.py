"""Engines and transaction helpers.

SQLite is driven in manual-transaction mode (pysqlite `isolation_level=None`) so we control BEGIN exactly:
  * read engine  -> `BEGIN` (deferred): readers never block in WAL mode.
  * write engine -> `BEGIN IMMEDIATE`: the write lock is taken before any read inside the transaction, so
    "read revision, compare, update" can never interleave with another writer. Waiting writers queue on
    `busy_timeout` instead of failing with a lock-upgrade error.
Both engines point at the same file. Non-SQLite URLs get plain engines (PostgreSQL is untested; see Architecture D4).
"""
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import ApiError


def make_engine(url: str, *, immediate: bool, busy_timeout_ms: int) -> Engine:
    if not url.startswith("sqlite"):
        return create_engine(url, pool_pre_ping=True)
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
        try:
            session.connection()  # acquires the write lock now (BEGIN IMMEDIATE)
            yield session
            session.commit()
        except OperationalError as exc:
            session.rollback()
            if "locked" in str(exc).lower() or "busy" in str(exc).lower():
                raise ApiError(503, "DATABASE_BUSY", "The database is busy; retry shortly.") from exc
            raise
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    def dispose(self) -> None:
        self.read_engine.dispose()
        self.write_engine.dispose()
