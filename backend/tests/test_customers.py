import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.helpers import Team, create_customer, make_team, register_and_login

URL = "/api/v1/customers"


def org(team: Team) -> dict[str, str]:
    return {"organization_id": team.org_id}


# --- create -------------------------------------------------------------------------


def test_owner_and_admin_can_create_customer(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    for headers in (team.owner, team.admin):
        response = client.post(
            URL,
            params=org(team),
            headers=headers,
            json={
                "name": "  Acme Corp ",
                "contact_name": "Jane Doe",
                "email": "Jane@Acme.COM",
                "phone": "+1 (555) 010-9999",
                "website": "https://acme.com",
                "industry": "Manufacturing",
                "status": "active",
            },
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["organization_id"] == team.org_id
        assert body["name"] == "Acme Corp"
        assert body["email"] == "jane@acme.com"
        assert body["status"] == "active"
        assert body["created_at"] and body["updated_at"]


def test_create_defaults_to_lead_and_blank_optionals_become_null(
    client: TestClient, db: Session
) -> None:
    team = make_team(client, db)
    body = create_customer(client, team, contact_name="  ", email="", phone="", website="")
    assert body["status"] == "lead"
    assert body["contact_name"] is None
    assert body["email"] is None and body["phone"] is None and body["website"] is None


def test_member_cannot_create_customer(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    response = client.post(URL, params=org(team), json={"name": "X"}, headers=team.member)
    assert response.status_code == 403
    assert client.get(URL, params=org(team), headers=team.owner).json()["total"] == 0


def test_create_requires_auth_and_org_membership(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    assert client.post(URL, params=org(team), json={"name": "X"}).status_code == 401
    _, outsider = register_and_login(client, "outsider@example.com")
    assert (
        client.post(URL, params=org(team), json={"name": "X"}, headers=outsider).status_code == 404
    )
    assert client.post(URL, json={"name": "X"}, headers=team.owner).status_code == 422
    unknown = {"organization_id": str(uuid.uuid4())}
    assert (
        client.post(URL, params=unknown, json={"name": "X"}, headers=team.owner).status_code == 404
    )


def test_create_validation(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    invalid = [
        {"name": "   "},
        {"name": "x" * 201},
        {"name": "A", "email": "not-an-email"},
        {"name": "A", "phone": "abc"},
        {"name": "A", "website": "ftp://acme.com"},
        {"name": "A", "website": "acme.com"},
        {"name": "A", "status": "vip"},
        {"name": "A", "industry": "x" * 101},
        {},
    ]
    for body in invalid:
        response = client.post(URL, params=org(team), json=body, headers=team.owner)
        assert response.status_code == 422, body


def test_client_cannot_override_organization_via_body(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    other = make_team(client, db, prefix="other-")
    response = client.post(
        URL,
        params=org(team),
        json={"name": "Sneaky", "organization_id": other.org_id},
        headers=team.owner,
    )
    assert response.status_code == 201
    assert response.json()["organization_id"] == team.org_id


# --- read ---------------------------------------------------------------------------


def test_any_member_can_read_customer(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    for headers in (team.owner, team.admin, team.member):
        response = client.get(f"{URL}/{customer['id']}", headers=headers)
        assert response.status_code == 200
        assert response.json()["id"] == customer["id"]


def test_get_unknown_or_malformed_id(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    assert client.get(f"{URL}/{uuid.uuid4()}", headers=team.owner).status_code == 404
    assert client.get(f"{URL}/not-a-uuid", headers=team.owner).status_code == 422


def test_customer_endpoints_require_auth(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    cid = customer["id"]
    assert client.get(URL, params=org(team)).status_code == 401
    assert client.get(f"{URL}/{cid}").status_code == 401
    assert client.patch(f"{URL}/{cid}", json={"name": "Z"}).status_code == 401
    assert client.delete(f"{URL}/{cid}").status_code == 401


# --- update -------------------------------------------------------------------------


def test_patch_changes_only_sent_fields(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team, contact_name="Jane", industry="Retail")
    response = client.patch(
        f"{URL}/{customer['id']}", json={"status": "inactive"}, headers=team.admin
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "inactive"
    assert body["name"] == "Acme Corp" and body["contact_name"] == "Jane"
    assert body["industry"] == "Retail"
    assert body["organization_id"] == team.org_id


def test_patch_can_clear_optional_field_but_not_required_ones(
    client: TestClient, db: Session
) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team, contact_name="Jane")
    url = f"{URL}/{customer['id']}"
    cleared = client.patch(url, json={"contact_name": None}, headers=team.owner)
    assert cleared.status_code == 200 and cleared.json()["contact_name"] is None
    assert client.patch(url, json={"name": None}, headers=team.owner).status_code == 422
    assert client.patch(url, json={"status": None}, headers=team.owner).status_code == 422
    assert client.patch(url, json={"name": "  "}, headers=team.owner).status_code == 422


def test_patch_cannot_move_customer_to_another_organization(
    client: TestClient, db: Session
) -> None:
    team = make_team(client, db)
    other = make_team(client, db, prefix="other-")
    customer = create_customer(client, team)
    client.patch(
        f"{URL}/{customer['id']}", json={"organization_id": other.org_id}, headers=team.owner
    )
    still = client.get(f"{URL}/{customer['id']}", headers=team.owner).json()
    assert still["organization_id"] == team.org_id


def test_member_cannot_update_or_delete_customer(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    customer = create_customer(client, team)
    url = f"{URL}/{customer['id']}"
    assert client.patch(url, json={"name": "Hacked"}, headers=team.member).status_code == 403
    assert client.delete(url, headers=team.member).status_code == 403
    assert client.get(url, headers=team.owner).json()["name"] == "Acme Corp"


# --- delete -------------------------------------------------------------------------


def test_owner_and_admin_can_delete_customer(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    for headers in (team.owner, team.admin):
        customer = create_customer(client, team)
        url = f"{URL}/{customer['id']}"
        assert client.delete(url, headers=headers).status_code == 204
        assert client.get(url, headers=headers).status_code == 404
        assert client.delete(url, headers=headers).status_code == 404


# --- list: pagination, search, filter, ordering --------------------------------------


def seed(client: TestClient, team: Team) -> None:
    rows = [
        ("Alpha Industries", "Alice Smith", "lead"),
        ("Beta Logistics", "Bob Jones", "active"),
        ("Gamma Foods", "Carol Smith", "active"),
        ("Delta 100% Organic", "Dan Brown", "inactive"),
        ("Epsilon_Labs", None, "lead"),
    ]
    for name, contact, status in rows:
        create_customer(client, team, name=name, contact_name=contact, status=status)


def listing(client: TestClient, team: Team, **params) -> dict:
    response = client.get(URL, params={**org(team), **params}, headers=team.member)
    assert response.status_code == 200, response.text
    return response.json()


def test_list_pagination_is_stable_and_complete(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    seed(client, team)
    seen: list[str] = []
    for offset in (0, 2, 4):
        page = listing(client, team, limit=2, offset=offset)
        assert page["total"] == 5 and page["limit"] == 2 and page["offset"] == offset
        seen += [c["id"] for c in page["items"]]
    assert len(seen) == 5 and len(set(seen)) == 5
    # Same query twice returns the same order.
    again = [c["id"] for c in listing(client, team, limit=100)["items"]]
    assert again == seen
    assert listing(client, team, limit=2, offset=10)["items"] == []


def test_list_default_order_is_newest_first(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    seed(client, team)
    # Rows in one test transaction share now(); give them distinct creation times.
    base = datetime(2026, 1, 1, tzinfo=UTC)
    order = ["Alpha Industries", "Beta Logistics", "Gamma Foods", "Delta 100% Organic"]
    for days, name in enumerate(order):
        db.execute(
            text("UPDATE customers SET created_at = :t WHERE name = :n"),
            {"t": base + timedelta(days=days), "n": name},
        )
    db.execute(
        text("UPDATE customers SET created_at = :t WHERE name = 'Epsilon_Labs'"),
        {"t": base - timedelta(days=1)},
    )
    names = [c["name"] for c in listing(client, team)["items"]]
    assert names == [
        "Delta 100% Organic",
        "Gamma Foods",
        "Beta Logistics",
        "Alpha Industries",
        "Epsilon_Labs",
    ]


def test_list_pagination_bounds_validated(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}, {"limit": "x"}):
        response = client.get(URL, params={**org(team), **params}, headers=team.owner)
        assert response.status_code == 422, params


def test_list_search_matches_name_and_contact_case_insensitively(
    client: TestClient, db: Session
) -> None:
    team = make_team(client, db)
    seed(client, team)
    assert {c["name"] for c in listing(client, team, search="alpha")["items"]} == {
        "Alpha Industries"
    }
    smiths = {c["name"] for c in listing(client, team, search="SMITH")["items"]}
    assert smiths == {"Alpha Industries", "Gamma Foods"}
    assert listing(client, team, search="nomatch")["total"] == 0


def test_list_search_treats_wildcards_literally(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    seed(client, team)
    assert [c["name"] for c in listing(client, team, search="%")["items"]] == ["Delta 100% Organic"]
    assert [c["name"] for c in listing(client, team, search="_")["items"]] == ["Epsilon_Labs"]


def test_list_status_filter_and_combined_filters(client: TestClient, db: Session) -> None:
    team = make_team(client, db)
    seed(client, team)
    assert listing(client, team, status="active")["total"] == 2
    assert listing(client, team, status="lead")["total"] == 2
    assert listing(client, team, status="inactive")["total"] == 1
    combined = listing(client, team, status="active", search="smith")
    assert [c["name"] for c in combined["items"]] == ["Gamma Foods"]
    response = client.get(URL, params={**org(team), "status": "vip"}, headers=team.owner)
    assert response.status_code == 422


def test_list_only_returns_the_requested_organizations_customers(
    client: TestClient, db: Session
) -> None:
    team = make_team(client, db)
    other = make_team(client, db, prefix="other-")
    create_customer(client, team, name="Mine")
    create_customer(client, other, name="Theirs")
    assert [c["name"] for c in listing(client, team)["items"]] == ["Mine"]
    response = client.get(URL, params=org(other), headers=team.owner)
    assert response.status_code == 404
