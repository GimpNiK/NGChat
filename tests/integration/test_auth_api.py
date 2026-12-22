import uuid
import pytest


@pytest.mark.asyncio
async def test_login_unknown_email_returns_code_sent(client):
    r = await client.post("/api/auth/login", json={"email": "nobody@tsu.tula.ru"})
    assert r.status_code == 200
    assert r.json()["status"] == "code_sent"


@pytest.mark.asyncio
async def test_verify_invalid_user_403(client):
    r = await client.post("/api/auth/verify",
                          json={"email": "nobody@tsu.tula.ru", "code": "000000"})
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_refresh_invalid_token_403(client):
    r = await client.post("/api/auth/refresh",
                          json={"refresh_token": "bad", "device_id": str(uuid.uuid4())})
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_logout_unknown_device_204(client):
    r = await client.post("/api/auth/logout",
                          json={"device_id": str(uuid.uuid4())})
    assert r.status_code == 200
    assert r.json()["status"] == "logged_out"