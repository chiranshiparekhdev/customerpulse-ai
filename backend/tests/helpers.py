import uuid
from dataclasses import dataclass

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Membership, Role

PASSWORD = "correct-horse-battery"


def register(client: TestClient, email: str = "alice@example.com", **overrides) -> dict:
    body = {"name": "Alice", "email": email, "password": PASSWORD, **overrides}
    response = client.post("/api/v1/auth/register", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def login_headers(client: TestClient, email: str, password: str = PASSWORD) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def register_and_login(client: TestClient, email: str) -> tuple[dict, dict[str, str]]:
    data = register(client, email)
    return data, login_headers(client, email)


# --- multi-user fixtures for authorization tests -------------------------------------


@dataclass
class Team:
    """An organization with one user of each role. There is no invite API yet, so the
    admin and member are attached to the owner's organization directly in the database."""

    org_id: str
    owner: dict[str, str]
    admin: dict[str, str]
    member: dict[str, str]
    user_ids: dict[str, str]  # role name -> user id


def make_team(client: TestClient, db: Session, prefix: str = "") -> Team:
    owner, owner_headers = register_and_login(client, f"{prefix}owner@example.com")
    org_id = owner["organization"]["id"]
    headers = {"owner": owner_headers}
    user_ids = {"owner": owner["user"]["id"]}
    for role in (Role.ADMIN, Role.MEMBER):
        data, h = register_and_login(client, f"{prefix}{role.value}@example.com")
        db.add(
            Membership(
                organization_id=uuid.UUID(org_id), user_id=uuid.UUID(data["user"]["id"]), role=role
            )
        )
        headers[role.value] = h
        user_ids[role.value] = data["user"]["id"]
    db.flush()
    return Team(org_id, headers["owner"], headers["admin"], headers["member"], user_ids)


def create_customer(client: TestClient, team: Team, **overrides) -> dict:
    body = {"name": "Acme Corp", **overrides}
    response = client.post(
        "/api/v1/customers", params={"organization_id": team.org_id}, json=body, headers=team.owner
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_interaction(
    client: TestClient, customer_id: str, headers: dict[str, str], **overrides
) -> dict:
    body = {"type": "call", "subject": "Kickoff call", **overrides}
    response = client.post(
        f"/api/v1/customers/{customer_id}/interactions", json=body, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()
