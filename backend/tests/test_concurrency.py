"""Concurrency and atomicity on a file-backed SQLite database. Each thread has its own HTTP client (own cookie jar
copy) and every request gets its own database connection, so these are genuinely independent writers."""
import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.core.config import Settings
from app.core.security import COOKIE_NAME
from app.db.models import ActionEvent, Attempt, Decision, Result, RubricVersion
from app.db.session import Database
from app.main import create_app
from app.scenarios.loader import canonical_hash
from app.scoring.engine import score
from tests.conftest import Api, evidence_used, submission


def clone(api: Api, app) -> Api:  # noqa: ANN001
    other = Api(app)
    other.id = api.id
    other.c.cookies.set(COOKIE_NAME, api.c.cookies.get(COOKIE_NAME), path="/api")
    return other


def race(n: int, fn):  # noqa: ANN001, ANN201
    barrier = threading.Barrier(n)

    def run(i: int):  # noqa: ANN202
        barrier.wait()
        return fn(i)

    with ThreadPoolExecutor(n) as pool:
        return list(pool.map(run, range(n)))


def raw_count(settings: Settings, model, **where) -> int:
    with Database(settings.database_url).read() as s:
        return s.scalar(select(func.count()).select_from(model).filter_by(**where))


def test_concurrent_saves_with_same_base_revision_exactly_one_wins(app, settings):
    a = Api(app)
    a.start()
    a.open("EV-001")
    base = submission("excellent")["decisions"]["F1"]
    clients = [clone(a, app) for _ in range(8)]
    labels = ["CONFIRMED", "SUSPECTED", "BENIGN", "INSUFFICIENT"]
    results = race(8, lambda i: clients[i].decide("F1", base | {"classification": labels[i % 4], "evidence": ["EV-001"], "rationale": f"t{i}"}, 0))
    codes = sorted(r.status_code for r in results)
    assert codes == [200] + [409] * 7
    assert {r.json()["error"]["code"] for r in results if r.status_code == 409} == {"STALE_REVISION"}
    assert raw_count(settings, ActionEvent, attempt_id=a.id, type="DECISION_SAVED") == 1
    assert a.c.get(a.url("")).json()["decisions"]["F1"]["revision"] == 1


def test_no_lost_updates_under_contention(app, settings):
    a = Api(app)
    a.start()
    a.open("EV-001")
    clients = [clone(a, app) for _ in range(4)]
    wins = [0] * 4

    def worker(i: int) -> None:
        for n in range(10):
            while True:  # optimistic loop: read the current revision, write against it, retry on 409
                cur = clients[i].c.get(a.url("")).json()["decisions"].get("F1", {"revision": 0})["revision"]
                r = clients[i].decide("F1", {"classification": "SUSPECTED", "identity_claim": "UNCONFIRMED", "evidence": ["EV-001"], "rationale": f"{i}-{n}"}, cur)
                assert r.status_code in (200, 409), r.text
                if r.status_code == 200:
                    wins[i] += 1
                    break

    race(4, worker)
    final = a.c.get(a.url("")).json()["decisions"]["F1"]
    assert sum(wins) == 40 and final["revision"] == 40  # every success bumped the revision exactly once
    assert raw_count(settings, ActionEvent, attempt_id=a.id, type="DECISION_SAVED") == 40


def test_concurrent_submissions_yield_one_identical_result(app, settings):
    a = Api(app)
    a.start()
    a.play(submission("excellent"))
    clients = [clone(a, app) for _ in range(8)]
    results = race(8, lambda i: clients[i].submit())
    assert [r.status_code for r in results] == [200] * 8
    assert len({r.json()["snapshot_sha256"] for r in results}) == 1 and {r.json()["total"] for r in results} == {100}
    assert raw_count(settings, Result, attempt_id=a.id) == 1
    assert raw_count(settings, ActionEvent, attempt_id=a.id, type="SUBMITTED") == 1


def test_save_versus_submit_race_is_consistent(app, settings):
    """Whichever side wins, the stored result equals a re-score of its own snapshot and no write lands after finalisation."""
    sub = submission("excellent")
    saw = set()
    for _ in range(12):
        a = Api(app)
        a.start()
        a.play(sub)
        saver, submitter = clone(a, app), clone(a, app)
        changed = sub["decisions"]["F1"] | {"classification": "CONFIRMED"}
        out = race(2, lambda i: saver.decide("F1", changed, 1) if i == 0 else submitter.submit())
        save, sub_r = out
        assert sub_r.status_code == 200
        with Database(settings.database_url).read() as s:
            row = s.scalar(select(Result).where(Result.attempt_id == a.id))
            rubric = s.get(RubricVersion, row.rubric_version_id).definition
            final = s.scalar(select(Decision).where(Decision.attempt_id == a.id, Decision.finding_code == "F1"))
            assert final.payload == row.state_snapshot["decisions"]["F1"]  # nothing changed after the snapshot
            assert row.snapshot_sha256 == canonical_hash(row.state_snapshot)
            assert score(rubric, row.state_snapshot)["total"] == row.total
        if save.status_code == 200:
            saw.add("save_first")
            assert row.state_snapshot["decisions"]["F1"]["classification"] == "CONFIRMED" and row.total == 94  # A1.c loses its 6 points
        else:
            saw.add("submit_first")
            assert save.status_code == 409 and save.json()["error"]["code"] == "ATTEMPT_SUBMITTED" and row.total == 100
    assert saw  # at least one ordering observed (both usually are)


def test_failed_submit_rolls_back_completely(app, settings, monkeypatch):
    import app.services.attempts as svc

    a = Api(app)
    a.start()
    a.play(submission("excellent"))
    monkeypatch.setattr(svc, "score", lambda *_: (_ for _ in ()).throw(RuntimeError("engine exploded")))
    quiet = TestClient(app, raise_server_exceptions=False)
    quiet.cookies.set(COOKIE_NAME, a.c.cookies.get(COOKIE_NAME), path="/api")
    assert quiet.post(a.url("/submit"), json={}).status_code == 500
    assert raw_count(settings, Result) == 0 and raw_count(settings, ActionEvent, attempt_id=a.id, type="SUBMITTED") == 0
    assert a.c.get(a.url("")).json()["status"] == "IN_PROGRESS"
    monkeypatch.undo()
    assert a.submit().json()["total"] == 100  # and a clean retry succeeds


def test_failure_after_partial_write_rolls_back_the_save(app, settings, monkeypatch):
    import app.services.attempts as svc

    a = Api(app)
    a.start()
    a.open("EV-001")
    real = svc._event
    monkeypatch.setattr(svc, "_event", lambda s, aid, t, *r, **k: (_ for _ in ()).throw(RuntimeError("journal down")) if t == "DECISION_SAVED" else real(s, aid, t, *r, **k))
    quiet = TestClient(app, raise_server_exceptions=False)
    quiet.cookies.set(COOKIE_NAME, a.c.cookies.get(COOKIE_NAME), path="/api")
    r = quiet.put(a.url("/decisions/F1"), json={"payload": submission("excellent")["decisions"]["F1"] | {"evidence": ["EV-001"]}, "base_revision": 0})
    assert r.status_code == 500
    assert raw_count(settings, Decision, attempt_id=a.id) == 0  # decision row and evidence links vanished with the failed event
    with Database(settings.database_url).read() as s:
        assert s.scalar(select(func.count()).select_from(text("evidence_links"))) == 0


def test_busy_database_returns_503_and_readers_are_not_blocked(tmp_path):
    cfg = Settings(database_url=f"sqlite:///{(tmp_path / 'busy.db').as_posix()}", sqlite_busy_timeout_ms=200, attempts_per_ip_per_hour=10_000)
    app = create_app(cfg)
    with TestClient(app):
        a = Api(app)
        a.start()
        a.open("EV-001")
        blocker = Database(cfg.database_url, 200)
        with blocker.write() as held:  # another writer holds the lock longer than the busy timeout
            held.execute(text("UPDATE attempts SET updated_at = updated_at"))
            r = a.decide("F1", submission("excellent")["decisions"]["F1"] | {"evidence": ["EV-001"]})
            assert r.status_code == 503 and r.json()["error"]["code"] == "DATABASE_BUSY"
            assert a.c.get(a.url("")).status_code == 200  # WAL: readers proceed while a writer holds the lock
        assert a.decide("F1", submission("excellent")["decisions"]["F1"] | {"evidence": ["EV-001"]}).status_code == 200
