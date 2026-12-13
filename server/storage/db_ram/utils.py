import asyncio
import redis.asyncio as aioredis

from config import settings
from .__init__ import *
redis = aioredis.from_url(settings.DB_CASHE_URL,protocol=2, decode_responses=True)
WS = WS_Connect(redis)


async def run_ws_server():
    return asyncio.create_task(WS.listen())