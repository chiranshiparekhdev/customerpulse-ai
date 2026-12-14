import uuid

from fastapi.testclient import TestClient

from tests.helpers import register_and_login


def test_create_organization_makes_caller_owner(client: TestClient) -> None:
    _, headers = register_and_login(client, "alice@example.com")
    response = client.post("/api/v1/organizations", json={"name": "  Second Org "}, headers=headers)
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Second Org"
    assert body["role"] == "owner"
    assert body["slug"].startswith("second-org-")


def test_create_organization_requires_auth_and_valid_name(client: TestClient) -> None:
    assert client.post("/api/v1/organizations", json={"name": "X"}).status_code == 401
    _, headers = register_and_login(client, "alice@example.com")
    response = client.post("/api/v1/organizations", json={"name": ""}, headers=headers)
    assert response.status_code == 422


def test_same_name_organizations_get_distinct_slugs(client: TestClient) -> None:
    _, headers = register_and_login(client, "alice@example.com")
    slugs = {
        client.post("/api/v1/organizations", json={"name": "Dup"}, headers=headers).json()["slug"]
        for _ in range(3)
    }
    assert len(slugs) == 3


def test_list_returns_only_my_organizations(client: TestClient) -> None:
    alice, alice_h = register_and_login(client, "alice@example.com")
    bob, bob_h = register_and_login(client, "bob@example.com")
    client.post("/api/v1/organizations", json={"name": "Alice Two"}, headers=alice_h)

    alice_orgs = client.get("/api/v1/organizations", headers=alice_h).json()
    bob_orgs = client.get("/api/v1/organizations", headers=bob_h).json()

    assert len(alice_orgs) == 2  # registration org + the one just created
    assert [o["id"] for o in bob_orgs] == [bob["organization"]["id"]]
    assert bob["organization"]["id"] not in {o["id"] for o in alice_orgs}


def test_get_own_organization(client: TestClient) -> None:
    alice, headers = register_and_login(client, "alice@example.com")
    org_id = alice["organization"]["id"]
    response = client.get(f"/api/v1/organizations/{org_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["id"] == org_id
    assert response.json()["role"] == "owner"


def test_cross_organization_access_is_blocked(client: TestClient) -> None:
    alice, _ = register_and_login(client, "alice@example.com")
    _, bob_headers = register_and_login(client, "bob@example.com")

    forbidden = client.get(
        f"/api/v1/organizations/{alice['organization']['id']}", headers=bob_headers
    )
    nonexistent = client.get(f"/api/v1/organizations/{uuid.uuid4()}", headers=bob_headers)

    assert forbidden.status_code == 404
    # Indistinguishable from an organization that does not exist: no ID probing.
    assert forbidden.json() == nonexistent.json()
    assert nonexistent.status_code == 404


def test_get_organization_requires_auth_and_valid_uuid(client: TestClient) -> None:
    alice, headers = register_and_login(client, "alice@example.com")
    org_id = alice["organization"]["id"]
    assert client.get(f"/api/v1/organizations/{org_id}").status_code == 401
    assert client.get("/api/v1/organizations/not-a-uuid", headers=headers).status_code == 422


def test_user_can_belong_to_multiple_organizations(client: TestClient) -> None:
    alice, headers = register_and_login(client, "alice@example.com")
    second = client.post("/api/v1/organizations", json={"name": "Two"}, headers=headers).json()
    for org_id in (alice["organization"]["id"], second["id"]):
        assert client.get(f"/api/v1/organizations/{org_id}", headers=headers).status_code == 200
