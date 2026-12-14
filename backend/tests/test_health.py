from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.main import app
from app.services import health as health_service

client = TestClient(app)

UNREACHABLE_DB = "postgresql+psycopg://x:x@localhost:1/x?connect_timeout=1"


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


def test_real_checks_report_error_when_unreachable(monkeypatch) -> None:
    # Tests have a real database, so point the check at a dead one explicitly.
    monkeypatch.setattr(health_service, "get_engine", lambda: create_engine(UNREACHABLE_DB))
    assert health_service.check_database() == "error"
    # conftest sets REDIS_URL to a closed port.
    assert health_service.check_redis() == "error"
