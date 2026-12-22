import pytest
from services.chats import ChatService
from services.errors import ValidationError


@pytest.mark.asyncio
async def test_create_dm_requires_exactly_one_member(db_session, actor_student, teacher):
    # пустой список — кидает
    with pytest.raises(ValidationError):
        await ChatService.create_chat(actor_student, "DM", None, None, [])

    # два разных участника — кидает (len(set) == 2 != 1)
    with pytest.raises(ValidationError):
        await ChatService.create_chat(actor_student, "DM", None, None,
                                      [teacher.id, actor_student.user_id])

    # два одинаковых — set схлопывается до 1, не кидает
    result = await ChatService.create_chat(actor_student, "DM", None, None,
                                           [teacher.id, teacher.id])
    assert result.id is not None


@pytest.mark.asyncio
async def test_create_dm_deduplicates(db_session, actor_student, teacher):
    svc = ChatService
    c1 = await svc.create_chat(actor_student, "DM", None, None, [teacher.id])
    c2 = await svc.create_chat(actor_student, "DM", None, None, [teacher.id])
    assert c1.id == c2.id


@pytest.mark.asyncio
async def test_create_class_requires_title(db_session, actor_teacher):
    svc = ChatService
    with pytest.raises(ValidationError):
        await svc.create_chat(actor_teacher, "CLASS", None, None, [])