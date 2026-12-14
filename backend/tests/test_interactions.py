import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.helpers import create_customer, create_interaction, make_team

CUSTOMERS = "/api/v1/customers"
INTERACTIONS = "/api/v1/interactions"


def test_every_role_can_create_interaction_and_author_is_recorded(
    client: TestClient, db: Session
) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    for role in ("owner", "admin", "member"):
        headers = getattr(team, role)
        body = create_interaction(
            client, customer["id"], headers, type="meeting", subject=f"By {role}", notes="Notes"
        )
        assert body["created_by_id"] == team.user_ids[role]
        assert body["organization_id"] == team.org_id
        assert body["customer_id"] == customer["id"]
        assert body["type"] == "meeting" and body["notes"] == "Notes"
        assert body["occurred_at"]  # defaults to now


def test_create_interaction_validation(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    url = f"{CUSTOMERS}/{create_customer(client, team)['id']}/interactions"
    invalid = [
        {"type": "call", "subject": "  "},
        {"type": "call", "subject": "x" * 256},
        {"type": "fax", "subject": "S"},
        {"subject": "No type"},
        {"type": "call"},
        {"type": "call", "subject": "S", "occurred_at": "2026-01-01T10:00:00"},  # naive
        {"type": "call", "subject": "S", "occurred_at": "garbage"},
        {"type": "call", "subject": "S", "notes": "x" * 20001},
    ]
    for body in invalid:
        assert client.post(url, json=body, headers=team.member).status_code == 422, body


def test_create_interaction_with_explicit_timezone_aware_timestamp(
    client: TestClient, db: Session
) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    body = create_interaction(
        client, customer["id"], team.member, occurred_at="2026-03-01T09:30:00+02:00"
    )
    assert datetime.fromisoformat(body["occurred_at"]) == datetime(2026, 3, 1, 7, 30, tzinfo=UTC)


def test_create_interaction_for_unknown_customer_is_404(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    response = client.post(
        f"{CUSTOMERS}/{uuid.uuid4()}/interactions",
        json={"type": "call", "subject": "S"},
        headers=team.owner,
    )
    assert response.status_code == 404


def test_create_requires_auth(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    url = f"{CUSTOMERS}/{customer['id']}/interactions"
    assert client.post(url, json={"type": "call", "subject": "S"}).status_code == 401
    assert client.get(url).status_code == 401


def seed_timeline(client: TestClient, db: Session, team, customer_id: str) -> list[str]:
    """Create 5 interactions with known, distinct times; returns ids oldest -> newest."""
    ids = []
    base = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    # Created out of chronological order on purpose.
    for day in (3, 1, 4, 0, 2):
        row = create_interaction(
            client,
            customer_id,
            team.member,
            subject=f"Day {day}",
            occurred_at=(base + timedelta(days=day)).isoformat(),
        )
        ids.append((day, row["id"]))
    return [i for _, i in sorted(ids)]


def test_list_is_chronological_newest_first_by_default(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    oldest_first = seed_timeline(client, db, team, customer["id"])
    url = f"{CUSTOMERS}/{customer['id']}/interactions"

    desc = client.get(url, headers=team.member).json()
    assert [i["id"] for i in desc["items"]] == list(reversed(oldest_first))
    asc = client.get(url, params={"order": "asc"}, headers=team.member).json()
    assert [i["id"] for i in asc["items"]] == oldest_first
    assert client.get(url, params={"order": "sideways"}, headers=team.member).status_code == 422


def test_list_pagination(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    oldest_first = seed_timeline(client, db, team, customer["id"])
    url = f"{CUSTOMERS}/{customer['id']}/interactions"
    collected = []
    for offset in (0, 2, 4):
        page = client.get(
            url, params={"limit": 2, "offset": offset, "order": "asc"}, headers=team.owner
        ).json()
        assert page["total"] == 5
        collected += [i["id"] for i in page["items"]]
    assert collected == oldest_first
    for bad in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
        assert client.get(url, params=bad, headers=team.owner).status_code == 422


def test_list_only_includes_this_customers_interactions(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    c1, c2 = create_customer(client, team, name="One"), create_customer(client, team, name="Two")
    create_interaction(client, c1["id"], team.owner, subject="For one")
    create_interaction(client, c2["id"], team.owner, subject="For two")
    page = client.get(f"{CUSTOMERS}/{c1['id']}/interactions", headers=team.owner).json()
    assert [i["subject"] for i in page["items"]] == ["For one"]


def test_get_interaction(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    interaction = create_interaction(client, create_customer(client, team)["id"], team.admin)
    for headers in (team.owner, team.admin, team.member):
        response = client.get(f"{INTERACTIONS}/{interaction['id']}", headers=headers)
        assert response.status_code == 200 and response.json()["id"] == interaction["id"]
    assert client.get(f"{INTERACTIONS}/{uuid.uuid4()}", headers=team.owner).status_code == 404
    assert client.get(f"{INTERACTIONS}/nope", headers=team.owner).status_code == 422
    assert client.get(f"{INTERACTIONS}/{interaction['id']}").status_code == 401


def test_member_can_edit_and_delete_own_interaction(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    mine = create_interaction(client, customer["id"], team.member, subject="Mine")
    url = f"{INTERACTIONS}/{mine['id']}"
    response = client.patch(url, json={"subject": "Edited", "type": "email"}, headers=team.member)
    assert response.status_code == 200
    assert response.json()["subject"] == "Edited" and response.json()["type"] == "email"
    assert response.json()["notes"] is None
    assert client.delete(url, headers=team.member).status_code == 204
    assert client.get(url, headers=team.member).status_code == 404


def test_member_cannot_edit_or_delete_someone_elses_interaction(
    client: TestClient, db: Session
) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    theirs = create_interaction(client, customer["id"], team.admin, subject="Admin's")
    url = f"{INTERACTIONS}/{theirs['id']}"
    assert client.patch(url, json={"subject": "Hax"}, headers=team.member).status_code == 403
    assert client.delete(url, headers=team.member).status_code == 403
    assert client.get(url, headers=team.owner).json()["subject"] == "Admin's"


def test_owner_and_admin_can_edit_and_delete_any_interaction(
    client: TestClient, db: Session
) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    for manager in (team.owner, team.admin):
        row = create_interaction(client, customer["id"], team.member, subject="Member's")
        url = f"{INTERACTIONS}/{row['id']}"
        patched = client.patch(url, json={"notes": "Reviewed"}, headers=manager)
        assert patched.status_code == 200 and patched.json()["notes"] == "Reviewed"
        assert patched.json()["created_by_id"] == team.user_ids["member"]  # author unchanged
        assert client.delete(url, headers=manager).status_code == 204


def test_patch_validation_and_immutable_fields(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    other_customer = create_customer(client, team, name="Other")
    row = create_interaction(client, customer["id"], team.member)
    url = f"{INTERACTIONS}/{row['id']}"
    for body in (
        {"subject": None},
        {"type": None},
        {"occurred_at": None},
        {"subject": " "},
        {"type": "fax"},
        {"occurred_at": "2026-01-01T10:00:00"},
    ):
        assert client.patch(url, json=body, headers=team.member).status_code == 422, body
    # Notes may be cleared.
    assert client.patch(url, json={"notes": None}, headers=team.member).status_code == 200
    # customer_id / organization_id / created_by_id are not editable and are ignored.
    client.patch(
        url,
        json={
            "customer_id": other_customer["id"],
            "organization_id": str(uuid.uuid4()),
            "created_by_id": team.user_ids["owner"],
        },
        headers=team.member,
    )
    after = client.get(url, headers=team.member).json()
    assert after["customer_id"] == customer["id"]
    assert after["organization_id"] == team.org_id
    assert after["created_by_id"] == team.user_ids["member"]


def test_interaction_mutations_require_auth(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    row = create_interaction(client, create_customer(client, team)["id"], team.owner)
    url = f"{INTERACTIONS}/{row['id']}"
    assert client.patch(url, json={"subject": "X"}).status_code == 401
    assert client.delete(url).status_code == 401


def test_deleting_customer_removes_its_interactions(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    row = create_interaction(client, customer["id"], team.member)
    assert client.delete(f"{CUSTOMERS}/{customer['id']}", headers=team.owner).status_code == 204
    assert client.get(f"{INTERACTIONS}/{row['id']}", headers=team.owner).status_code == 404
