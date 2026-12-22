import pytest
from core.security import create_access_token


def auth_header(user):
    token = create_access_token(user.id, user.role.value)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_get_me(client, student):
    r = await client.get("/api/users/me", headers=auth_header(student))
    assert r.status_code == 200
    assert r.json()["id"] == str(student.id)
    assert r.json()["full_name"] == "Иван Студентов"


@pytest.mark.asyncio
async def test_get_me_unauthorized(client):
    r = await client.get("/api/users/me")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_create_user_requires_moderator(client, student, moderator):
    # студент не может
    r = await client.post("/api/users/", headers=auth_header(student),
                          json={"role": "STUDENT", "full_name": "Новый"})
    assert r.status_code == 403

    # модератор может
    r = await client.post("/api/users/", headers=auth_header(moderator),
                          json={"role": "STUDENT", "full_name": "Новый"})
    assert r.status_code == 200
    assert r.json()["full_name"] == "Новый"


@pytest.mark.asyncio
async def test_update_user_persists(client, moderator, student):
    r = await client.patch(f"/api/users/{student.id}",
                           headers=auth_header(moderator),
                           json={"full_name": "Изменённый"})
    assert r.status_code == 200
    assert r.json()["full_name"] == "Изменённый"

    # проверяем, что реально сохранилось
    r2 = await client.get(f"/api/users/{student.id}", headers=auth_header(moderator))
    assert r2.json()["full_name"] == "Изменённый"


@pytest.mark.asyncio
async def test_delete_user_soft(client, moderator, student):
    r = await client.delete(f"/api/users/{student.id}", headers=auth_header(moderator))
    assert r.status_code == 204

    # после удаления не должен находиться
    r2 = await client.get(f"/api/users/{student.id}", headers=auth_header(moderator))
    assert r2.status_code == 404


@pytest.mark.asyncio
async def test_get_users_list(client, moderator, student, teacher):
    r = await client.get("/api/users/", headers=auth_header(moderator))
    assert r.status_code == 200
    items = r.json()["items"]
    assert any(u["id"] == str(student.id) for u in items)
    assert any(u["id"] == str(teacher.id) for u in items)