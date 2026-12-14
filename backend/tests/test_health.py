from fastapi.testclient import TestClient

from app.main import app
from app.services import health as health_service

client = TestClient(app)


def test_liveness_ok() -> None:
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_readiness_ok(monkeypatch) -> None:
    monkeypatch.setattr(health_service, "check_database", lambda: "ok")
    monkeypatch.setattr(health_service, "check_redis", lambda: "ok")
    r = client.get("/api/v1/health/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "checks": {"database": "ok", "redis": "ok"}}


def test_readiness_returns_503_when_dependency_down(monkeypatch) -> None:
    monkeypatch.setattr(health_service, "check_database", lambda: "ok")
    monkeypatch.setattr(health_service, "check_redis", lambda: "error")
    r = client.get("/api/v1/health/ready")
    assert r.status_code == 503
    assert r.json()["checks"] == {"database": "ok", "redis": "error"}


def test_real_checks_report_error_when_unreachable() -> None:
    # conftest points at closed ports, so real checks must fail cleanly (not raise).
    assert health_service.check_database() == "error"
    assert health_service.check_redis() == "error"
