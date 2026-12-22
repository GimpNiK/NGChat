import pytest
from services.messages import MessageService
from services.errors import ForbiddenError, ValidationError
from storage.db_orm import Chat, ChatMember, ChatType, ChatMemberRole


@pytest.mark.asyncio
async def test_send_message_not_member_forbidden(db_session, actor_student, teacher):
    svc = MessageService
    chat = Chat(type=ChatType.CUSTOM, title="Чужой чат", created_by_id=teacher.id)
    db_session.add(chat)
    await db_session.flush()

    with pytest.raises(ForbiddenError):
        await svc.send_message(actor_student, chat.id, "привет")


@pytest.mark.asyncio
async def test_send_message_empty_text_validation(db_session, actor_student):
    svc = MessageService
    chat = Chat(type=ChatType.CUSTOM, title="Чат", created_by_id=actor_student.user_id)
    db_session.add(chat)
    await db_session.flush()
    db_session.add(ChatMember(
        chat_id=chat.id, user_id=actor_student.user_id, role=ChatMemberRole.OWNER,
    ))
    await db_session.flush()

    with pytest.raises(ValidationError):
        await svc.send_message(actor_student, chat.id, "   ")


@pytest.mark.asyncio
async def test_send_message_success(db_session, actor_student):
    svc = MessageService
    chat = Chat(type=ChatType.CUSTOM, title="Чат", created_by_id=actor_student.user_id)
    db_session.add(chat)
    await db_session.flush()
    db_session.add(ChatMember(
        chat_id=chat.id, user_id=actor_student.user_id, role=ChatMemberRole.OWNER,
    ))
    await db_session.flush()

    msg = await svc.send_message(actor_student, chat.id, "Привет")
    assert msg.text == "Привет"
    assert msg.chat_id == chat.id
    assert msg.seq == 1