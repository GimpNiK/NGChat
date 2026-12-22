# tests/conftest.py
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "server"
sys.path.insert(0, str(SERVER))
sys.path.insert(0, str(SERVER / "core"))

from dotenv import load_dotenv
load_dotenv(SERVER / ".env")

import uuid
from contextlib import asynccontextmanager

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from storage.db_orm import (
    Base, User, UserRole, Chat, ChatMember, ChatType, ChatMemberRole,
)
import storage
from schemas.actor import Actor
from core.init_Fast_API import app


# ---------- Тестовая БД (SQLite in-memory) ----------
@pytest_asyncio.fixture(scope="function")
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with Session() as session:
        yield session

    await engine.dispose()


# ---------- Подмена get_db_orm во ВСЕХ сервисах ----------
@pytest_asyncio.fixture(scope="function", autouse=True)
async def patch_get_db(db_session, monkeypatch):
    @asynccontextmanager
    async def _get_db():
        try:
            yield db_session
            await db_session.commit()
        except Exception:
            await db_session.rollback()
            raise

    # 1. storage.get_db_orm
    monkeypatch.setattr(storage, "get_db_orm", _get_db, raising=False)

    # 2. сервисы, где get_db_orm импортирован напрямую
    import importlib
    for mod_name in (
        "services.auth",
        "services.users",
        "services.chats",
        "services.messages",
        "services.broadcasts",
        "services.search",
    ):
        try:
            mod = importlib.import_module(mod_name)
        except Exception:
            continue
        if hasattr(mod, "get_db_orm"):
            monkeypatch.setattr(mod, "get_db_orm", _get_db)


# ---------- HTTP-клиент (для интеграционных тестов) ----------
@pytest_asyncio.fixture(scope="function")
async def client(patch_get_db):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---------- Фикстуры пользователей ----------
@pytest_asyncio.fixture
async def student(db_session):
    u = User(
        role=UserRole.STUDENT,
        full_name="Иван Студентов",
        group_name="ПИ-21-1",
        email="student@tsu.tula.ru",
    )
    db_session.add(u)
    await db_session.flush()
    return u


@pytest_asyncio.fixture
async def teacher(db_session):
    u = User(
        role=UserRole.TEACHER,
        full_name="Пётр Преподов",
        position="Доцент",
        email="teacher@tsu.tula.ru",
    )
    db_session.add(u)
    await db_session.flush()
    return u


@pytest_asyncio.fixture
async def moderator(db_session):
    u = User(
        role=UserRole.MODERATOR,
        full_name="Модератов",
        email="mod@tsu.tula.ru",
    )
    db_session.add(u)
    await db_session.flush()
    return u


@pytest.fixture
def actor_student(student):
    return Actor(user_id=student.id, role=UserRole.STUDENT)


@pytest.fixture
def actor_teacher(teacher):
    return Actor(user_id=teacher.id, role=UserRole.TEACHER)


@pytest.fixture
def actor_moderator(moderator):
    return Actor(user_id=moderator.id, role=UserRole.MODERATOR)

# в conftest.py — добавить
@pytest_asyncio.fixture(scope="function", autouse=True)
async def patch_redis(monkeypatch):
    try:
        import fakeredis.aioredis
        fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    except ImportError:
        pytest.skip("fakeredis not installed")

    # патчим в services.auth (там redis импортирован напрямую)
    import services.auth as sa
    monkeypatch.setattr(sa, "redis", fake, raising=False)

    # и в storage.db_ram.ws_users (если используется в тестах)
    try:
        import storage.db_ram.ws_users as wu
        monkeypatch.setattr(wu, "r", fake, raising=False)
    except Exception:
        pass
    # ---------- Мок Redis (fakeredis) ----------
@pytest_asyncio.fixture(scope="function", autouse=True)
async def patch_redis(monkeypatch):
    try:
        import fakeredis.aioredis
    except ImportError:
        pytest.skip("fakeredis not installed")

    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)

    # storage.db_ram.redis_client — там создаётся глобальный клиент
    try:
        import storage.db_ram.redis_client as rc
        monkeypatch.setattr(rc, "redis", fake, raising=False)
    except Exception:
        pass

    # storage.db_ram.ws_users — там redis импортирован как r
    try:
        import storage.db_ram.ws_users as wu
        monkeypatch.setattr(wu, "r", fake, raising=False)
    except Exception:
        pass

    # services.auth — там redis импортирован напрямую
    try:
        import services.auth as sa
        monkeypatch.setattr(sa, "redis", fake, raising=False)
    except Exception:
        pass

    # storage (если redis реэкспортирован)
    try:
        import storage
        monkeypatch.setattr(storage, "redis", fake, raising=False)
    except Exception:
        pass

    yield fake


# ---------- Мок EventPublisher (чтобы не ходить в Redis Pub/Sub) ----------
@pytest_asyncio.fixture(scope="function", autouse=True)
async def patch_events(monkeypatch):
    from services import events as ev

    async def _noop(*args, **kwargs):
        return None

    for name in (
        "new_message", "message_edited", "message_deleted", "message_read",
        "chat_created", "chat_updated", "chat_members_changed", "chat_deleted",
        "user_status_changed", "user_profile_updated", "user_updated",
    ):
        if hasattr(ev.EventPublisher, name):
            monkeypatch.setattr(ev.EventPublisher, name, _noop)

@pytest_asyncio.fixture(scope="function", autouse=True)
async def force_debug_off(monkeypatch):
    from config import settings
    monkeypatch.setattr(settings, "MODE_IS_DEBUG", False)