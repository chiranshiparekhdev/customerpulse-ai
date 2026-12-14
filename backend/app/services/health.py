"""Dependency checks used by the readiness endpoint."""

import logging

import redis
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_engine
from app.schemas.health import ReadinessResponse, Status

logger = logging.getLogger(__name__)


def check_database() -> Status:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return "ok"
    except Exception:  # any failure means "not ready"; details are logged, not returned
        logger.exception("Database readiness check failed")
        return "error"


def check_redis() -> Status:
    try:
        client = redis.Redis.from_url(
            get_settings().redis_url, socket_connect_timeout=2, socket_timeout=2
        )
        try:
            client.ping()
        finally:
            client.close()
        return "ok"
    except Exception:
        logger.exception("Redis readiness check failed")
        return "error"


def get_readiness() -> ReadinessResponse:
    checks = {"database": check_database(), "redis": check_redis()}
    status: Status = "ok" if all(v == "ok" for v in checks.values()) else "error"
    return ReadinessResponse(status=status, checks=checks)
