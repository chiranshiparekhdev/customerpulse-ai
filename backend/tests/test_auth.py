import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Membership, Role, User
from tests.helpers import PASSWORD, login_headers, register


def test_register_success_creates_user_org_and_owner_membership(
    client: TestClient, db: Session
) -> None:
    data = register(client, "alice@example.com", organization_name="Acme Inc")

    assert data["user"]["email"] == "alice@example.com"
    assert data["organization"]["name"] == "Acme Inc"
    assert data["organization"]["slug"].startswith("acme-inc-")

    membership = db.scalars(
        select(Membership).where(Membership.user_id == uuid.UUID(data["user"]["id"]))
    ).one()
    assert str(membership.organization_id) == data["organization"]["id"]
    assert membership.role == Role.OWNER


def test_register_never_exposes_password_or_hash(client: TestClient, db: Session) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "A", "email": "a@example.com", "password": PASSWORD},
    )
    assert response.status_code == 201
    assert "password" not in response.text.lower()
    assert "argon2" not in response.text
    stored = db.scalars(select(User)).one()
    assert stored.password_hash.startswith("$argon2id$")
    assert PASSWORD not in stored.password_hash


def test_register_default_organization_name(client: TestClient) -> None:
    data = register(client, "alice@example.com")
    assert data["organization"]["name"] == "Alice's Organization"


def test_register_duplicate_email_conflict_and_case_insensitive(
    client: TestClient, db: Session
) -> None:
    register(client, "alice@example.com")
    for email in ("alice@example.com", "ALICE@Example.com"):
        response = client.post(
            "/api/v1/auth/register",
            json={"name": "X", "email": email, "password": PASSWORD},
        )
        assert response.status_code == 409
    # Failed registrations must not leave orphan users/orgs behind.
    assert db.scalar(select(func.count()).select_from(User)) == 1


def test_register_validation(client: TestClient) -> None:
    base = {"name": "A", "email": "a@example.com", "password": PASSWORD}
    bad_bodies = [
        {**base, "password": "short"},
        {**base, "email": "not-an-email"},
        {**base, "name": "   "},
        {**base, "password": "x" * 129},
    ]
    for body in bad_bodies:
        assert client.post("/api/v1/auth/register", json=body).status_code == 422


def test_login_success(client: TestClient) -> None:
    register(client, "alice@example.com")
    response = client.post(
        "/api/v1/auth/login", json={"email": "Alice@Example.com", "password": PASSWORD}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == get_settings().access_token_expire_minutes * 60
    assert body["access_token"]


def test_login_wrong_password_and_unknown_email_are_indistinguishable(
    client: TestClient,
) -> None:
    register(client, "alice@example.com")
    wrong_password = client.post(
        "/api/v1/auth/login", json={"email": "alice@example.com", "password": "nope-nope-nope"}
    )
    unknown_email = client.post(
        "/api/v1/auth/login", json={"email": "ghost@example.com", "password": "nope-nope-nope"}
    )
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert wrong_password.headers["www-authenticate"] == "Bearer"


def test_login_inactive_user_rejected_with_same_error(client: TestClient, db: Session) -> None:
    register(client, "alice@example.com")
    db.scalars(select(User)).one().is_active = False
    db.flush()
    response = client.post(
        "/api/v1/auth/login", json={"email": "alice@example.com", "password": PASSWORD}
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect email or password"}


def test_me_returns_current_user(client: TestClient) -> None:
    register(client, "alice@example.com")
    response = client.get("/api/v1/auth/me", headers=login_headers(client, "alice@example.com"))
    assert response.status_code == 200
    assert response.json()["email"] == "alice@example.com"
    assert "password_hash" not in response.json()


def test_me_without_token_is_401(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_with_invalid_tokens_is_401(client: TestClient) -> None:
    settings = get_settings()
    now = datetime.now(UTC)
    expired = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": now - timedelta(seconds=10)},
        settings.jwt_secret_key,
        algorithm="HS256",
    )
    forged = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": now + timedelta(minutes=5)},
        "another-secret-that-is-long-enough-for-hs256-ok",
        algorithm="HS256",
    )
    for token in (expired, forged, "garbage", ""):
        response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401, token


def test_valid_token_for_deleted_user_is_401(client: TestClient, db: Session) -> None:
    register(client, "alice@example.com")
    headers = login_headers(client, "alice@example.com")
    db.delete(db.scalars(select(User)).one())
    db.flush()
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_deactivated_user_loses_access_with_existing_token(client: TestClient, db: Session) -> None:
    register(client, "alice@example.com")
    headers = login_headers(client, "alice@example.com")
    db.scalars(select(User)).one().is_active = False
    db.flush()
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
