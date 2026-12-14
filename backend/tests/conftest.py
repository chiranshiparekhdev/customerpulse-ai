"""Test setup.

Tests NEVER touch the development database. They use a separate database named
"<dev db>_test" (or TEST_DATABASE_URL) on the same PostgreSQL server. It is created if
missing and migrated with Alembic, so the migration itself is exercised. Each test runs
inside a transaction that is rolled back.

This module must configure the environment before any `app` module reads settings.
"""

import os
from collections.abc import Iterator

# Fixed test-only secret; never a real one.
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-not-for-production-use-0123456789"

from app.core.config import Settings, get_settings


def _test_database_url() -> str:
    from sqlalchemy.engine import make_url

    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        url = make_url(explicit)
    else:
        dev_url = make_url(Settings().database_url)  # DATABASE_URL from env or backend/.env
        url = dev_url.set(database=f"{dev_url.database}_test")
    if not (url.database or "").endswith("_test"):
        raise RuntimeError(f"Refusing to run tests against non-test database {url.database!r}")
    return url.render_as_string(hide_password=False)


TEST_DATABASE_URL = _test_database_url()
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["REDIS_URL"] = "redis://localhost:1/0"  # nothing listens here; Redis is not used
get_settings.cache_clear()

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import app


def _ensure_database_exists(url: str) -> None:
    parsed = make_url(url)
    admin = create_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": parsed.database}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{parsed.database}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    _ensure_database_exists(TEST_DATABASE_URL)
    # env.py reads DATABASE_URL (the test URL set above), so this migrates the test DB.
    command.upgrade(Config("alembic.ini"), "head")
    eng = create_engine(TEST_DATABASE_URL)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """A session whose work (including service-level commits) is rolled back afterwards."""
    connection = engine.connect()
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def _override() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = _override
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
