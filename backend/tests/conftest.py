import copy
import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import REPO_ROOT, Settings
from app.main import create_app

FIXTURES = json.loads((REPO_ROOT / "scenarios" / "glass-ledger" / "fixtures" / "expected.json").read_text(encoding="utf-8"))
EVIDENCE_FIELDS = ("evidence", "risk_evidence", "policy_evidence")


def submission(name: str) -> dict:
    """Resolve a fixture (supports `from`/`only`/`override`) into concrete decisions and responses."""
    spec = FIXTURES["submissions"][name]
    base = copy.deepcopy(FIXTURES["submissions"][spec["from"]]) if "from" in spec else copy.deepcopy(spec)
    decisions, responses = base["decisions"], base["responses"]
    for code, change in spec.get("override", {}).items():
        decisions[code].update(change)
    if "only" in spec:
        decisions = {c: p for c, p in decisions.items() if c in spec["only"]}
    if spec.get("no_responses"):
        responses = {}
    return {"decisions": decisions, "responses": responses, "expected": spec["expected"],
            "confirm_incomplete": spec.get("confirm_incomplete", False)}


def evidence_used(decisions: dict) -> list[str]:
    return sorted({e for p in decisions.values() for f in EVIDENCE_FIELDS for e in p.get(f, [])})


PG_URL = os.environ.get("VEYRSEC_TEST_PG_URL")  # e.g. postgresql://postgres:pw@127.0.0.1:55432/veyr ; run the suite against PostgreSQL


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    if PG_URL:  # fresh empty schema per test; the app's own lifespan then migrates and seeds it
        from sqlalchemy import create_engine, text
        eng = create_engine(PG_URL.replace("postgresql://", "postgresql+psycopg://", 1), isolation_level="AUTOCOMMIT")
        with eng.connect() as c:
            c.execute(text("DROP SCHEMA public CASCADE"))
            c.execute(text("CREATE SCHEMA public"))
        eng.dispose()
        return Settings(database_url=PG_URL, attempts_per_ip_per_hour=10_000)
    return Settings(database_url=f"sqlite:///{(tmp_path / 'veyr.db').as_posix()}", attempts_per_ip_per_hour=10_000)


@pytest.fixture
def app(settings):
    application = create_app(settings)
    with TestClient(application):  # runs lifespan: migrate + seed on a real file
        yield application


class Api:
    """One candidate: its own client, therefore its own cookie jar (an independent session)."""

    def __init__(self, app):  # noqa: ANN001
        self.c = TestClient(app)
        self.id: str | None = None

    def start(self) -> str:
        r = self.c.post("/api/attempts")
        assert r.status_code == 201, r.text
        self.id = r.json()["id"]
        return self.id

    def url(self, tail: str) -> str:
        return f"/api/attempts/{self.id}{tail}"

    def open(self, *codes: str) -> None:
        for code in codes:
            assert self.c.get(self.url(f"/evidence/{code}")).status_code == 200

    def decide(self, code: str, payload: dict, rev: int = 0):  # noqa: ANN201
        return self.c.put(self.url(f"/decisions/{code}"), json={"payload": payload, "base_revision": rev})

    def respond(self, code: str, choices: dict, text: str = "", status: str = "DRAFT", rev: int = 0):  # noqa: ANN201
        return self.c.put(self.url(f"/responses/{code}"), json={"choices": choices, "draft_text": text, "status": status, "base_revision": rev})

    def play(self, sub: dict) -> None:
        self.open(*evidence_used(sub["decisions"]))
        for code, payload in sub["decisions"].items():
            r = self.decide(code, payload)
            assert r.status_code == 200, r.text
        for code, choices in sub["responses"].items():
            r = self.respond(code, choices, FIXTURES["reply"], "READY")
            assert r.status_code == 200, r.text

    def submit(self, confirm: bool = False):  # noqa: ANN201
        return self.c.post(self.url("/submit"), json={"confirm_incomplete": confirm})


@pytest.fixture
def api(app) -> Api:
    a = Api(app)
    a.start()
    return a
