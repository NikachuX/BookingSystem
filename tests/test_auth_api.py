from uuid import uuid4

import pytest


async def test_registration_login_directory_and_lookup(auth_client):
    client = auth_client
    body = {
        "email": "employee@example.com",
        "password": "AccountPassword123!",
        "full_name": "Тестовый Сотрудник",
    }
    created = await client.post("/register", json=body)
    assert created.status_code == 201
    user = created.json()
    assert user["role"] == "employee" and "password" not in user
    duplicate = await client.post("/register", json={**body, "email": "EMPLOYEE@example.com"})
    assert duplicate.status_code == 409
    for login in [
        {"email": body["email"], "password": "wrong"},
        {"email": "missing@example.com", "password": "wrong"},
    ]:
        result = await client.post("/login", json=login)
        assert result.status_code == 401 and result.json()["error"]["code"] == "invalid_credentials"
    login = await client.post("/login", json={"email": body["email"], "password": body["password"]})
    assert login.status_code == 200
    headers = {"Authorization": "Bearer " + login.json()["token"]}
    assert (await client.get("/user", headers=headers)).json()["id"] == user["id"]
    assert (await client.get("/users")).status_code == 401
    assert len((await client.get("/users", params={"search": "сотруд"}, headers=headers)).json()) == 1
    assert (await client.get("/users", params={"search": "%"}, headers=headers)).json() == []
    result = await client.post(
        "/users/lookup", json={"user_ids": [user["id"], str(uuid4())]}, headers=headers
    )
    assert [u["id"] for u in result.json()] == [user["id"]]


@pytest.mark.parametrize(
    "patch", [{"role": "admin"}, {"password": "short"}, {"email": "not-email"}, {"full_name": " "}]
)
async def test_registration_rejects_privilege_and_invalid_data(auth_client, patch):
    result = await auth_client.post(
        "/register",
        json={"email": "new@example.com", "password": "SomePassword123!", "full_name": "New User", **patch},
    )
    assert result.status_code == 422
