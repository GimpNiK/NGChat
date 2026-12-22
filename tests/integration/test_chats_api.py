import pytest
from core.security import create_access_token


def auth_header(user):
    return {"Authorization": f"Bearer {create_access_token(user.id, user.role.value)}"}


@pytest.mark.asyncio
async def test_create_dm_and_list(client, student, teacher):
    r = await client.post("/api/chats/", headers=auth_header(student),
                          json={"type": "DM", "member_ids": [str(teacher.id)]})
    assert r.status_code == 200
    chat_id = r.json()["id"]
    assert r.json()["type"] == "DM"

    r2 = await client.get("/api/chats/", headers=auth_header(student))
    assert r2.status_code == 200
    assert any(c["id"] == chat_id for c in r2.json()["items"])


@pytest.mark.asyncio
async def test_create_dm_deduplicates(client, student, teacher):
    r1 = await client.post("/api/chats/", headers=auth_header(student),
                           json={"type": "DM", "member_ids": [str(teacher.id)]})
    r2 = await client.post("/api/chats/", headers=auth_header(student),
                           json={"type": "DM", "member_ids": [str(teacher.id)]})
    assert r1.json()["id"] == r2.json()["id"]


@pytest.mark.asyncio
async def test_get_chat_members(client, student, teacher):
    r = await client.post("/api/chats/", headers=auth_header(student),
                          json={"type": "DM", "member_ids": [str(teacher.id)]})
    chat_id = r.json()["id"]

    r2 = await client.get(f"/api/chats/{chat_id}/members",
                          headers=auth_header(student))
    assert r2.status_code == 200
    items = r2.json()["items"]
    assert len(items) == 2
    user_ids = {m["user_id"] for m in items}
    assert str(student.id) in user_ids
    assert str(teacher.id) in user_ids


@pytest.mark.asyncio
async def test_non_member_cannot_read_chat(client, student, teacher, moderator):
    # student создаёт чат с teacher
    r = await client.post("/api/chats/", headers=auth_header(student),
                          json={"type": "DM", "member_ids": [str(teacher.id)]})
    chat_id = r.json()["id"]

    # moderator не участник — не может читать
    r2 = await client.get(f"/api/chats/{chat_id}",
                          headers=auth_header(moderator))
    assert r2.status_code == 403