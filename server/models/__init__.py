from config import settings

from contextlib import asynccontextmanager
from typing import AsyncGenerator

import redis.asyncio as aioredis

from .postgre import *
from .ws import *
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
    expire_on_commit=False,   # объекты доступны после commit
    future=True,
)


@asynccontextmanager
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    s = _SessionMaker()
    try:
        yield s
        await s.commit()
    except Exception:
        await s.rollback()
        raise
    finally:
        await s.close()



redis = aioredis.from_url(settings.DB_CASHE_URL,protocol=2, decode_responses=True)
WS = WS_Connect(redis)

#init
async def create_db() -> None:
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print(f"✅ Создано таблиц: {list(Base.metadata.tables.keys())}")
async def run_ws_server():
    return asyncio.create_task(WS.listen())