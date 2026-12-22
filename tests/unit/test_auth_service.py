import pytest
from services.auth import AuthService
from services.errors import ForbiddenError


@pytest.mark.asyncio
async def test_request_login_code_unknown_email_returns_silently(db_session):
    svc = AuthService()
    # не должно кидать исключение
    await svc.request_login_code("nobody@tsu.tula.ru")


@pytest.mark.asyncio
async def test_verify_code_invalid_user_forbidden(db_session):
    svc = AuthService()
    with pytest.raises(ForbiddenError):
        await svc.verify_code("nobody@tsu.tula.ru", "000000")


@pytest.mark.asyncio
async def test_verify_code_wrong_code_forbidden(db_session, student, monkeypatch):
    svc = AuthService()
    # код не запрашивали → ключа в Redis нет
    with pytest.raises(ForbiddenError):
        await svc.verify_code(student.email, "123456")