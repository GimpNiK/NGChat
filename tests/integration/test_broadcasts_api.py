import pytest
from core.security import create_access_token


def auth_header(user):
    return {"Authorization": f"Bearer {create_access_token(user.id, user.role.value)}"}


@pytest.mark.asyncio
async def test_send_broadcast_to_chat(client, teacher, student):
    # создаём чат
    r = await client.post("/api/chats/", headers=auth_header(teacher),
                          json={"type": "CUSTOM", "title": "Поток",
                                "member_ids": [str(student.id)]})
    chat_id = r.json()["id"]

    # рассылка
    r2 = await client.post("/api/broadcasts/send", headers=auth_header(teacher),
                           json={"target": {"type": "CHAT", "id": chat_id},
                                 "text": "Объявление"})
    assert r2.status_code == 200
    assert r2.json()["status"] == "sent"


@pytest.mark.asyncio
async def test_student_cannot_send_broadcast(client, student):
    r = await client.post("/api/broadcasts/send", headers=auth_header(student),
                          json={"target": {"type": "CHAT", "id": "x"}, "text": "x"})
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_create_broadcast_group(client, teacher, student):
    r = await client.post("/api/broadcasts/groups", headers=auth_header(teacher),
                          json={"title": "Группа",
                                "targets": [{"type": "USER", "id": str(student.id)}]})
    assert r.status_code == 200
    assert r.json()["title"] == "Группа"
    assert r.json()["targets_count"] == 1