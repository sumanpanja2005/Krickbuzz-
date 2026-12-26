import pytest


@pytest.mark.asyncio
async def test_health_endpoint(client):
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_signup_login_duplicate_and_invalid_password(client):
    signup_resp = await client.post(
        "/api/auth/signup",
        json={"email": "fan@example.com", "password": "password123", "name": "Fan One"},
    )
    assert signup_resp.status_code == 201
    body = signup_resp.json()
    assert "token" in body
    assert body["user"]["email"] == "fan@example.com"
    assert body["user"]["role"] == "fan"

    # Duplicate email rejected
    dup_resp = await client.post(
        "/api/auth/signup",
        json={"email": "fan@example.com", "password": "password123", "name": "Fan Dup"},
    )
    assert dup_resp.status_code == 409

    # Valid login
    login_resp = await client.post(
        "/api/auth/login",
        json={"email": "fan@example.com", "password": "password123"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["user"]["name"] == "Fan One"

    # Wrong password rejected
    bad_resp = await client.post(
        "/api/auth/login",
        json={"email": "fan@example.com", "password": "wrongpassword"},
    )
    assert bad_resp.status_code == 401


@pytest.mark.asyncio
async def test_protected_and_admin_authorization(client, fan_auth, admin_auth):
    # Unauthenticated /me rejected
    assert (await client.get("/api/auth/me")).status_code == 401

    # Fan can access /me
    me_resp = await client.get("/api/auth/me", headers=fan_auth["headers"])
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "fan"

    # Unauthenticated simulate rejected
    assert (await client.post("/api/matches/demo/simulate")).status_code == 401

    # Fan simulate rejected with 403
    assert (
        await client.post("/api/matches/demo/simulate", headers=fan_auth["headers"])
    ).status_code == 403

    # Admin simulate allowed
    sim_resp = await client.post("/api/matches/demo/simulate", headers=admin_auth["headers"])
    assert sim_resp.status_code == 200
    assert sim_resp.json()["event"]["seq"] == 1
