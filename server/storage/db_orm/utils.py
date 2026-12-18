from config import settings

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from .__init__ import Base

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


_engine = create_async_engine(
    settings.DB_URL,
    pool_pre_ping=True,
    future=True,
)

_SessionMaker = async_sessionmaker(
    bind=_engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,   
    future=True,
)


@asynccontextmanager
async def get_db_orm() -> AsyncGenerator[AsyncSession, None]:
    s = _SessionMaker()
    try:
        yield s
        await s.commit()
    except Exception:
        await s.rollback()
        raise
    finally:
        await s.close()


async def create_db_orm() -> None:
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print(f"✅ Создано таблиц: {list(Base.metadata.tables.keys())}")

from sqlalchemy import text

async def recreate_db_orm() -> None:
    async with _engine.begin() as conn:
        # Удаляем ВСЕ таблицы в public схеме с каскадом
        await conn.execute(text("DROP SCHEMA public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
        
        # Создаём таблицы заново из ORM-моделей
        await conn.run_sync(Base.metadata.create_all)
    
    print(f"✅ Пересоздано таблиц: {list(Base.metadata.tables.keys())}")

async def close_db_orm():
    return await _engine.dispose()