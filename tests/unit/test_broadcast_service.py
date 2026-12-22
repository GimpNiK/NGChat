import pytest
from services.broadcasts import BroadcastService
from services.errors import ForbiddenError, ValidationError
from schemas.broadcast import BroadcastGroupCreate


@pytest.mark.asyncio
async def test_send_broadcast_forbidden_for_student(db_session, actor_student):
    svc = BroadcastService
    with pytest.raises(ForbiddenError):
        await svc.send_broadcast(actor_student, {"type": "CHAT", "id": "x"}, "text")


@pytest.mark.asyncio
async def test_create_group_empty_title_validation(db_session, actor_teacher):
    svc = BroadcastService
    with pytest.raises(ValidationError):
        await svc.create_broadcast_group(
            actor_teacher,
            BroadcastGroupCreate(title="   ", targets=[]),
        )