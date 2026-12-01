"""Phase 04 operational hardening: client-address trust, write rate limit, production config, error/log hygiene."""
import json
import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


def _app(tmp_path, **kw):
    return create_app(Settings(database_url=f"sqlite:///{(tmp_path / 'h.db').as_posix()}", **kw))


def test_spoofed_forwarded_for_cannot_dodge_the_attempt_limit_by_default(tmp_path):
    app = _app(tmp_path, attempts_per_ip_per_hour=2)
    with TestClient(app):
        codes = [TestClient(app).post("/api/attempts", headers={"x-forwarded-for": f"203.0.113.{i}"}).status_code for i in range(3)]
    assert codes == [201, 201, 429]  # hops=0: the header is ignored


def test_a_configured_edge_header_is_the_client_address_and_other_headers_stay_ignored(tmp_path):
    app = _app(tmp_path, attempts_per_ip_per_hour=1, client_ip_header="x-real-ip")
    with TestClient(app):
        post = lambda real, xff="9.9.9.9": TestClient(app).post(  # noqa: E731
            "/api/attempts", headers={"x-real-ip": real, "x-forwarded-for": xff}).status_code
        assert [post("198.51.100.7"), post("198.51.100.7", "8.8.8.8"), post("198.51.100.8")] == [201, 429, 201]


def test_writes_are_rate_limited_per_ownership_cookie(tmp_path):
    app = _app(tmp_path, write_requests_per_minute=3)
    with TestClient(app):
        c = TestClient(app)
        aid = c.post("/api/attempts").json()["id"]  # counted against the client address: no cookie existed yet
        body = {"text": "x", "base_revision": 0}  # 422 (evidence not opened) still counts: the limit guards the route
        codes = [c.put(f"/api/attempts/{aid}/notes/EV-001", json=body).status_code for _ in range(4)]
        assert codes == [422, 422, 422, 429]
        assert TestClient(app).post("/api/attempts").status_code == 201  # another client is unaffected


def test_production_refuses_unsafe_cookie_and_origin_config():
    with pytest.raises(ValidationError, match="VEYRSEC_COOKIE_SECURE"):
        Settings(environment="production", allowed_origins=["https://x.example"])
    with pytest.raises(ValidationError, match="https://"):
        Settings(environment="production", cookie_secure=True, allowed_origins=["http://localhost:3000"])
    Settings(environment="production", cookie_secure=True, allowed_origins=["https://x.example"])


def test_production_hides_api_docs_and_api_responses_are_locked_down(tmp_path):
    prod = _app(tmp_path, environment="production", cookie_secure=True, allowed_origins=["https://x.example"])
    with TestClient(prod) as c:
        assert c.get("/api/docs").status_code == 404 and c.get("/api/openapi.json").status_code == 404
        r = c.get("/api/health")
        assert "default-src 'none'" in r.headers["content-security-policy"] and r.headers["x-request-id"]


def test_unhandled_error_is_generic_correlated_and_logs_no_content(tmp_path):
    app = _app(tmp_path)

    @app.get("/api/boom")
    def boom():  # noqa: ANN202
        raise RuntimeError("candidate prose: password hunter2")

    lines: list[str] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            lines.append(record.getMessage())

    logging.getLogger("veyrsec").addHandler(h := Capture())
    try:
        with TestClient(app, raise_server_exceptions=False) as c:
            r = c.get("/api/boom", headers={"x-request-id": "trace-12345678", "cookie": "veyrsec_attempt=SECRETTOKEN"})
    finally:
        logging.getLogger("veyrsec").removeHandler(h)
    assert r.status_code == 500 and r.headers["x-request-id"] == "trace-12345678"
    assert r.json()["error"] == {"code": "INTERNAL_ERROR", "message": "Unexpected server error.", "request_id": "trace-12345678"}
    logged = "\n".join(lines)
    assert "RuntimeError" in logged and "trace-12345678" in logged
    assert "hunter2" not in logged and "SECRETTOKEN" not in logged
    assert all(json.loads(x)["event"] for x in lines)


def test_empty_environment_values_mean_unset(monkeypatch):
    """docker-compose hands unset `${VAR:-}` through as an empty string; that used to crash the API at startup."""
    monkeypatch.setenv("VEYRSEC_COOKIE_SECURE", "")
    monkeypatch.setenv("VEYRSEC_CLIENT_IP_HEADER", "")
    s = Settings()
    assert s.cookie_secure is None and s.client_ip_header is None


def test_padding_citations_to_the_cap_earns_less_than_precise_citation_and_exceeding_it_is_rejected(app):
    from tests.conftest import EVIDENCE_FIELDS, Api, submission  # noqa: PLC0415

    a = Api(app)
    a.start()
    every = [e["code"] for e in a.c.get(a.url("/evidence")).json()]
    sub = submission("excellent")
    a.open(*every)
    over = {**sub["decisions"]["F1"], "evidence": every}
    assert a.decide("F1", over).status_code == 422 and len(every) > 5  # server-side cap of 5 per field
    for payload in sub["decisions"].values():
        for f in EVIDENCE_FIELDS:
            if f in payload:
                payload[f] = sorted(set(payload[f]) | set(every))[:5]  # keep the right items, pad up to the cap with noise
    for code, payload in sub["decisions"].items():
        assert a.decide(code, payload).status_code == 200, code
    for code, choices in sub["responses"].items():
        assert a.respond(code, choices, "x" * 40, "READY").status_code == 200
    total = a.submit().json()["total"]
    assert total < submission("excellent")["expected"]["total"], "indiscriminate citation must not earn full credit"


def test_error_bodies_carry_no_rubric_data(api):
    probes = [api.decide("F1", {"classification": "NOPE"}), api.decide("F99", {}), api.respond("M1", {"zzz": "q"}),
              api.c.put(api.url("/decisions/F1"), json={"payload": {}, "base_revision": 0, "score": 100}),
              api.c.get("/api/attempts/not-mine/result"), api.c.get(api.url("/result"))]
    for r in probes:
        assert r.status_code >= 400
        body = r.text
        for forbidden in ("points", "atoms", "explain", "FULL", "set_match", "tiers", "rubric.v1"):
            assert forbidden not in body, (r.status_code, forbidden)
