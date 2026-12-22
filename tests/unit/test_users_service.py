import uuid
import pytest
from services.users import UserService
from services.errors import NotFoundError, ValidationError


@pytest.mark.asyncio
async def test_create_user_system_forbidden(db_session):
    svc = UserService

    class Dummy:
        role = "SYSTEM"
        full_name = "X"

    with pytest.raises(ValidationError):
        await svc.create_user(Dummy())


@pytest.mark.asyncio
async def test_get_user_by_id_not_found(db_session):
    svc = UserService
    with pytest.raises(NotFoundError):
        await svc.get_user_by_id(uuid.uuid4())