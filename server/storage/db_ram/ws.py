import asyncio
import json
import uuid

import redis.asyncio as aioredis
from fastapi import WebSocket
from config import settings

class WS_Connect:
    def __init__(self, redis_client: aioredis.Redis):
        self.db = redis_client
        self.sockets: dict[str, WebSocket] = {}   # socket_id -> WebSocket

    async def listen(self) -> None:
        """Фоновый слушатель Redis. Запускается один раз в lifespan."""
        pubsub = self.db.pubsub()
        await pubsub.psubscribe("ws:user:*")
        async for msg in pubsub.listen():
            if msg["type"] != "pmessage":
                continue
            uid = msg["channel"].split(":", 2)[-1]
            for sid in await self.db.smembers(f"ws:user:{uid}"):
                sid =str(sid)
                ws = self.sockets.get(sid)
                if ws:
                    try:
                        await ws.send_text(msg["data"])
                    except Exception:
                        await self.disconnectBySocket(sid)

    async def create(self, user_id: uuid.UUID, socket: WebSocket) -> str:
        socket_id = uuid.uuid4().hex
        uid = str(user_id)
        self.sockets[socket_id] = socket
        pipe = self.db.pipeline()
        pipe.setex(f"ws:socket:{socket_id}", settings.WS_SOCKET_TTL_SEC, uid)
        pipe.sadd(f"ws:user:{uid}", socket_id)
        pipe.expire(f"ws:user:{uid}", settings.WS_SOCKET_TTL_SEC)
        await pipe.execute()
        return socket_id

    async def disconnectBySocket(self, socket_id: str) -> None:
        uid = await self.db.get(f"ws:socket:{socket_id}")
        if uid is None:
            return
        ws = self.sockets.pop(socket_id, None)
        if ws:
            try:
                await ws.close()
            except Exception:
                pass
        pipe = self.db.pipeline()
        pipe.delete(f"ws:socket:{socket_id}")
        pipe.srem(f"ws:user:{uid}", socket_id)
        await pipe.execute()

    async def sendByUserId(self, user_id: uuid.UUID, message: dict) -> None:
        await self.db.publish(f"ws:user:{user_id}", json.dumps(message, default=str))

   # async def readByUserId(self,user_id, data):
