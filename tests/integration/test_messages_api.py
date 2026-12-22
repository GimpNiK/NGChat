import pytest
from core.security import create_access_token


def auth_header(user):
    return {"Authorization": f"Bearer {create_access_token(user.id, user.role.value)}"}


@pytest.mark.asyncio
async def test_send_and_read_message(client, student, teacher):
    # создаём DM
    r = await client.post("/api/chats/", headers=auth_header(student),
                          json={"type": "DM", "member_ids": [str(teacher.id)]})
    chat_id = r.json()["id"]

    # отправляем
    r = await client.post("/api/messages/", headers=auth_header(student),
                          json={"chat_id": chat_id, "text": "Привет"})
    assert r.status_code == 200
    msg_id = r.json()["id"]
    assert r.json()["text"] == "Привет"

    # читаем
    r2 = await client.get(f"/api/messages/chat/{chat_id}",
                          headers=auth_header(teacher))
    assert r2.status_code == 200
    assert any(m["id"] == msg_id for m in r2.json()["items"])


@pytest.mark.asyncio
async def test_empty_message_422(client, student, teacher):
    r = await client.post("/api/chats/", headers=auth_header(student),
                          json={"type": "DM", "member_ids": [str(teacher.id)]})
    chat_id = r.json()["id"]

    r = await client.post("/api/messages/", headers=auth_header(student),
                          json={"chat_id": chat_id, "text": "   "})
    # Pydantic min_length=1 пропускает "   ", но сервис кидает ValidationError → 400/422
    assert r.status_code in (400, 422)


@pytest.mark.asyncio
async def test_reply_message(client, student, teacher):
    r = await client.post("/api/chats/", headers=auth_header(student),
                          json={"type": "DM", "member_ids": [str(teacher.id)]})
    chat_id = r.json()["id"]

    r = await client.post("/api/messages/", headers=auth_header(student),
                          json={"chat_id": chat_id, "text": "Первое"})
    parent_id = r.json()["id"]

    r2 = await client.post("/api/messages/reply", headers=auth_header(teacher),
                           json={"chat_id": chat_id, "reply_to_id": parent_id,
                                 "text": "Ответ"})
    assert r2.status_code == 200
    assert r2.json()["reply_to_id"] == parent_id


@pytest.mark.asyncio
async def test_delete_message(client, student, teacher):
    r = await client.post("/api/chats/", headers=auth_header(student),
                          json={"type": "DM", "member_ids": [str(teacher.id)]})
    chat_id = r.json()["id"]

    r = await client.post("/api/messages/", headers=auth_header(student),
                          json={"chat_id": chat_id, "text": "Удалить"})
    msg_id = r.json()["id"]

    r2 = await client.delete(f"/api/messages/{msg_id}",
                             headers=auth_header(student))
    assert r2.status_code == 204

    # после удаления не должно быть в списке
    r3 = await client.get(f"/api/messages/chat/{chat_id}",
                          headers=auth_header(teacher))
    assert not any(m["id"] == msg_id for m in r3.json()["items"])