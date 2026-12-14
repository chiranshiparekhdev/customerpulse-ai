"""Two organizations, each with a full team. Nothing in A may be reachable from B.

Every cross-tenant request must return the SAME 404 as a nonexistent ID (so IDs cannot
be probed), and must leave A's data untouched.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.helpers import (
    Team,
    create_customer,
    create_interaction,
    make_team,
    register_and_login,
)

CUSTOMERS = "/api/v1/customers"
INTERACTIONS = "/api/v1/interactions"


@pytest.fixture
def world(client: TestClient, db: Session):
    a = make_team(client, db, prefix="a-")
    b = make_team(client, db, prefix="b-")
    customer = create_customer(client, a, name="A's customer")
    interaction = create_interaction(client, customer["id"], a.member, subject="A's secret")
    return a, b, customer, interaction


def attackers(b: Team):
    return [b.owner, b.admin, b.member]  # even B's owner has no power in A


def test_cannot_read_write_or_delete_other_orgs_customer(client: TestClient, world) -> None:
    a, b, customer, _ = world
    url = f"{CUSTOMERS}/{customer['id']}"
    ghost = client.get(f"{CUSTOMERS}/{uuid.uuid4()}", headers=b.owner)
    for headers in attackers(b):
        for response in (
            client.get(url, headers=headers),
            client.patch(url, json={"name": "Pwned"}, headers=headers),
            client.delete(url, headers=headers),
        ):
            assert response.status_code == 404
            assert response.json() == ghost.json()
    assert client.get(url, headers=a.owner).json()["name"] == "A's customer"


def test_cannot_list_or_create_inside_other_orgs_customers(client: TestClient, world) -> None:
    a, b, _, _ = world
    params = {"organization_id": a.org_id}
    for headers in attackers(b):
        assert client.get(CUSTOMERS, params=params, headers=headers).status_code == 404
        created = client.post(CUSTOMERS, params=params, json={"name": "Planted"}, headers=headers)
        assert created.status_code == 404
    assert client.get(CUSTOMERS, params=params, headers=a.owner).json()["total"] == 1


def test_cannot_touch_other_orgs_interactions(client: TestClient, world) -> None:
    a, b, customer, interaction = world
    url = f"{INTERACTIONS}/{interaction['id']}"
    ghost = client.get(f"{INTERACTIONS}/{uuid.uuid4()}", headers=b.owner)
    for headers in attackers(b):
        for response in (
            client.get(url, headers=headers),
            client.patch(url, json={"subject": "Pwned"}, headers=headers),
            client.delete(url, headers=headers),
        ):
            assert response.status_code == 404
            assert response.json() == ghost.json()
    assert client.get(url, headers=a.owner).json()["subject"] == "A's secret"


def test_cannot_list_or_log_interactions_on_other_orgs_customer(client: TestClient, world) -> None:
    a, b, customer, _ = world
    url = f"{CUSTOMERS}/{customer['id']}/interactions"
    for headers in attackers(b):
        assert client.get(url, headers=headers).status_code == 404
        planted = client.post(url, json={"type": "call", "subject": "Planted"}, headers=headers)
        assert planted.status_code == 404
    assert client.get(url, headers=a.owner).json()["total"] == 1


def test_user_in_two_orgs_sees_each_orgs_data_separately(client: TestClient, db, world) -> None:
    from app.models import Membership, Role

    a, b, customer_a, _ = world
    customer_b = create_customer(client, b, name="B's customer")
    # Make B's member also a member (role: member) of A.
    db.add(
        Membership(
            organization_id=uuid.UUID(a.org_id),
            user_id=uuid.UUID(b.user_ids["member"]),
            role=Role.MEMBER,
        )
    )
    db.flush()
    both = b.member
    names_a = [
        c["name"]
        for c in client.get(CUSTOMERS, params={"organization_id": a.org_id}, headers=both).json()[
            "items"
        ]
    ]
    names_b = [
        c["name"]
        for c in client.get(CUSTOMERS, params={"organization_id": b.org_id}, headers=both).json()[
            "items"
        ]
    ]
    assert names_a == ["A's customer"] and names_b == ["B's customer"]
    # Role is per-organization: a manager in B is still only a member in A.
    assert client.get(f"{CUSTOMERS}/{customer_a['id']}", headers=both).status_code == 200
    assert (
        client.patch(
            f"{CUSTOMERS}/{customer_a['id']}", json={"name": "X"}, headers=both
        ).status_code
        == 403
    )
    assert customer_b["organization_id"] == b.org_id


def test_unrelated_user_with_no_membership_sees_nothing(client: TestClient, world) -> None:
    a, _, customer, interaction = world
    _, nobody = register_and_login(client, "nobody@example.com")
    assert client.get(f"{CUSTOMERS}/{customer['id']}", headers=nobody).status_code == 404
    assert client.get(f"{INTERACTIONS}/{interaction['id']}", headers=nobody).status_code == 404
    params = {"organization_id": a.org_id}
    assert client.get(CUSTOMERS, params=params, headers=nobody).status_code == 404
