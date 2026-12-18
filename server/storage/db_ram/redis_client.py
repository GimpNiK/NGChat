# storage/db_ram/redis_client.py
import redis.asyncio as aioredis
from config import settings

redis = aioredis.from_url(
    settings.DB_CASHE_URL,
    protocol=2,
    decode_responses=True,
)