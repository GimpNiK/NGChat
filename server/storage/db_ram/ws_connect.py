import asyncio
import json
import uuid

import redis.asyncio as aioredis
from fastapi import WebSocket

from config import settings
from .ws_users import UserWS
"""
пользователь(девайс-сокет) автоматически подписывается на получение новых сообщений их удаление и редактирование для всех чатов, + выборочно подписывается на статус пользователей (гуи подписывает на пользователей открытого чата, и лс видных в левой панели) 
все сообщения грузит по рест при переключении чата если он не синхронихирован иначе из кеша"""
# ---------- каналы Pub/Sub ----------
CHANNEL_USER = "ws:user:{user_id}"          # канал для отправки сообщений пользователю
CHANNEL_USER_PATTERN = "ws:user:*"          # шаблон подписки

class WS_Connect:
    def __init__(self, redis_client: aioredis.Redis):
        self.db = redis_client
        self.sockets: dict[str, WebSocket] = {}  # socket_id -> WebSocket

    async def listen(self) -> None:
        pubsub = self.db.pubsub()
        await pubsub.psubscribe(CHANNEL_USER_PATTERN)
        async for msg in pubsub.listen():
            if msg["type"] != "pmessage":
                continue
            uid = msg["channel"].split(":", 2)[-1]
            for sid in await UserWS.get_sockets(uid):
                ws = self.sockets.get(sid)
                if ws:
                    try:
                        await ws.send_text(msg["data"])
                    except Exception:
                        await self.disconnectBySocket(sid)

    async def connect(self, user_id: uuid.UUID, socket: WebSocket) -> str:
        socket_id = uuid.uuid4().hex
        self.sockets[socket_id] = socket
        await UserWS.add_socket(str(user_id), socket_id)
        return socket_id

    async def disconnectBySocket(self, socket_id: str) -> None:
        uid = await UserWS.get_user_by_socket(socket_id)
        if uid is None:
            return
        ws = self.sockets.pop(socket_id, None)
        if ws:
            try:
                await ws.close()
            except Exception:
                pass
        await UserWS.remove_socket(uid, socket_id)

    async def disconnectByUserId(self, user_id: uuid.UUID | str) -> int:
        uid = str(user_id)
        socket_ids = list(await UserWS.get_sockets(uid))
        if not socket_ids:
            return 0

        disconnected = 0
        for sid in socket_ids:
            await self.disconnectBySocket(sid)
            disconnected += 1

        return disconnected

    async def sendByUserId(self, user_id: uuid.UUID, message: dict) -> None:
        await self.db.publish(
            CHANNEL_USER.format(user_id=user_id),
            json.dumps(message, default=str),
        )

    async def disconnectAll(self) -> None:
        for socket_id in list(self.sockets.keys()):
            await self.disconnectBySocket(socket_id)

    async def cleanup_stale_sockets(self) -> int:
        stale: list[str] = []
        for socket_id in list(self.sockets.keys()):
            uid = await UserWS.get_user_by_socket(socket_id)
            if uid is None:
                stale.append(socket_id)

        for socket_id in stale:
            await self.disconnectBySocket(socket_id)

        return len(stale)