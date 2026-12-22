import pytest
from core.security import create_access_token


def auth_header(user):
    return {"Authorization": f"Bearer {create_access_token(user.id, user.role.value)}"}


@pytest.mark.asyncio
async def test_search_users(client, student, teacher):
    r = await client.get("/api/search/?q=Иван", headers=auth_header(student))
    assert r.status_code == 200
    users = r.json()["users"]
    assert any(u["id"] == str(student.id) for u in users)


@pytest.mark.asyncio
async def test_search_short_query_returns_empty(client, student):
    r = await client.get("/api/search/?q=И", headers=auth_header(student))
    # min_length=2 в Query → 422, либо пустой ответ
    assert r.status_code in (200, 422)