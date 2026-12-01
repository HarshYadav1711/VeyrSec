"""A complete assessment over REAL HTTP against a real uvicorn process, with the process killed and restarted mid-way.
This is the end-to-end run: create, inspect, classify, communicate, review, submit, retrieve."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from tests.conftest import FIXTURES, evidence_used, submission

BACKEND = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    def __init__(self, db: Path, port: int):
        self.db, self.port, self.proc = db, port, None
        self.base = f"http://127.0.0.1:{port}"

    def start(self) -> None:
        env = {**os.environ, "VEYRSEC_DATABASE_URL": f"sqlite:///{self.db.as_posix()}"}
        self.proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(self.port), "--log-level", "warning"],
                                     cwd=BACKEND, env=env)
        deadline = time.time() + 30
        while time.time() < deadline:
            try:
                if httpx.get(f"{self.base}/api/health/ready", timeout=1).status_code == 200:
                    return
            except httpx.HTTPError:
                time.sleep(0.2)
        raise RuntimeError("server did not become ready")

    def kill(self) -> None:  # hard kill (no graceful shutdown): simulates a crash
        self.proc.kill()
        self.proc.wait(timeout=10)


@pytest.fixture
def server(tmp_path):
    srv = Server(tmp_path / "persist.db", free_port())
    srv.start()
    yield srv
    if srv.proc.poll() is None:
        srv.kill()


def test_full_assessment_survives_backend_crash_and_restart(server):
    sub = submission("excellent")
    client = httpx.Client(base_url=server.base, timeout=10)
    assert client.get("/api/scenarios/glass-ledger").json()["title"] == "Operation Glass Ledger"
    started = client.post("/api/attempts")
    assert started.status_code == 201
    aid = started.json()["id"]
    for code in evidence_used(sub["decisions"]):  # inspect
        assert client.get(f"/api/attempts/{aid}/evidence/{code}").status_code == 200
    for code, payload in sub["decisions"].items():  # classify
        assert client.put(f"/api/attempts/{aid}/decisions/{code}", json={"payload": payload, "base_revision": 0}).status_code == 200

    server.kill()  # crash with the triage done but nothing communicated yet
    server.start()

    resumed = client.get("/api/attempts/current")  # the same cookie resumes the same attempt
    assert resumed.status_code == 200 and resumed.json()["id"] == aid
    assert set(resumed.json()["decisions"]) == set(sub["decisions"]) and resumed.json()["status"] == "IN_PROGRESS"
    for code, choices in sub["responses"].items():  # communicate
        body = {"choices": choices, "draft_text": FIXTURES["reply"], "status": "READY", "base_revision": 0}
        assert client.put(f"/api/attempts/{aid}/responses/{code}", json=body).status_code == 200
    review = client.get(f"/api/attempts/{aid}/review").json()
    assert review["ready_to_submit"] is True
    result = client.post(f"/api/attempts/{aid}/submit", json={})
    assert result.status_code == 200 and result.json()["total"] == 100

    server.kill()
    server.start()
    again = client.get(f"/api/attempts/{aid}/result")
    assert again.status_code == 200 and again.json() == result.json()  # identical after restart
    assert client.get(f"/api/attempts/{aid}").json()["status"] == "SUBMITTED"
    assert client.put(f"/api/attempts/{aid}/decisions/F1", json={"payload": sub["decisions"]["F1"], "base_revision": 1}).status_code == 409
    assert [s["score"] for s in again.json()["skills"]] == [40, 35, 25]
