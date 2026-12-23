import pytest
from conftest import ALICE, BOB

URL = "https://example.com/page?q=1"


def create(client, headers=ALICE, **body):
    return client.post("/v1/links", json={"url": URL, **body}, headers=headers)


def test_create_redirect_and_count_clicks(client):
    response = create(client)
    assert response.status_code == 201
    code = response.json()["code"]
    redirect = client.get(f"/v1/r/{code}")
    assert redirect.status_code == 302
    assert redirect.headers["location"] == URL
    assert client.get(f"/v1/links/{code}", headers=ALICE).json()["clicks"] == 1


def test_duplicate_returns_existing_link_per_user(client):
    first = create(client)
    again = create(client)
    assert again.status_code == 200
    assert again.json()["code"] == first.json()["code"]
    assert create(client, BOB).json()["code"] != first.json()["code"]


def test_custom_alias_conflict(client):
    assert create(client, custom_alias="my-link").status_code == 201
    response = create(client, BOB, custom_alias="my-link")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_expired_link_is_gone(client, clock):
    code = create(client, expires_in_seconds=10).json()["code"]
    assert client.get(f"/v1/r/{code}").status_code == 302
    clock.now += 10
    assert client.get(f"/v1/r/{code}").status_code == 410


def test_users_cannot_access_each_others_links(client):
    code = create(client).json()["code"]
    assert client.get(f"/v1/links/{code}", headers=BOB).status_code == 404
    assert client.delete(f"/v1/links/{code}", headers=BOB).status_code == 404
    assert client.delete(f"/v1/links/{code}", headers=ALICE).status_code == 204
    assert client.get(f"/v1/r/{code}").status_code == 404


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong-key-0000000000"}])
def test_authentication_required(client, headers):
    response = create(client, headers)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"url": "ftp://example.com"},
        {"url": "javascript:alert(1)"},
        {"url": "https://"},
        {"url": "https://user:pw@example.com"},
        {"url": "https://example.com:99999"},
        {"url": "https://exa mple.com"},
        {"url": "https://[bad"},
        {"url": "https://example.com/" + "a" * 2048},
        {"url": URL, "custom_alias": "a/b"},
        {"url": URL, "expires_in_seconds": 0},
        {"url": URL, "expires_in_seconds": "60"},
        {"url": URL, "unknown": 1},
    ],
)
def test_invalid_input(client, body):
    response = client.post("/v1/links", json=body, headers=ALICE)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_malformed_json_and_bad_code(client):
    headers = {**ALICE, "Content-Type": "application/json"}
    assert client.post("/v1/links", content="{", headers=headers).status_code == 422
    assert client.get("/v1/r/a!").status_code == 422
