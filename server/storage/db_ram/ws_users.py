import redis.asyncio as redis
from config import settings

from .redis_client import redis as r

SOCKET_TTL = settings.WS_SOCKET_TTL_SEC

LOCK_TIMEOUT_SEC = 5            # защита от взаимоблокировки, должна быть больше самой длинной команды
LOCK_BLOCKING_TIMEOUT_SEC = 2   # максимальное время ожидания блокировки

# ---------- ключи Redis ----------
KEY_USER_SOCKETS = "ws:user:{user_id}"   # db[user]={'socket1','socket2'}
KEY_USER_LOCK = "ws:lock:user:{user_id}" # db[user] = 'lock'
KEY_SOCKET_USER = "ws:socket:{socket_id}"   # String: db[socket] = user_id для disconnectBySocket

class UserWSTp:
    @staticmethod
    def _user_key(user_id: str) -> str:
        return KEY_USER_SOCKETS.format(user_id=user_id)

    @staticmethod
    def _lock_key(user_id: str) -> str:
        return KEY_USER_LOCK.format(user_id=user_id)

    @staticmethod
    def _socket_key(socket_id: str) -> str:
        return KEY_SOCKET_USER.format(socket_id=socket_id)


    def _lock(self, user_id: str):
        return r.lock(
            self._lock_key(user_id),
            timeout=LOCK_TIMEOUT_SEC,
            blocking_timeout=LOCK_BLOCKING_TIMEOUT_SEC,
        )

    async def add_socket(self, user_id: str, socket_id: str):
        async with self._lock(user_id):
            key = self._user_key(user_id)
            pipe = r.pipeline()
            pipe.set(self._socket_key(socket_id), user_id, ex=SOCKET_TTL)
            pipe.sadd(key, socket_id)
            pipe.sexpire(key, SOCKET_TTL, socket_id)
            await pipe.execute()

    async def refresh_socket_ttl(self, user_id: str, socket_id: str):
        async with self._lock(user_id):
            pipe = r.pipeline()
            pipe.expire(self._socket_key(socket_id), SOCKET_TTL)
            pipe.sexpire(self._user_key(user_id), SOCKET_TTL, socket_id)
            await pipe.execute()

    async def remove_socket(self, user_id: str, socket_id: str):
        async with self._lock(user_id):
            pipe = r.pipeline()
            pipe.delete(self._socket_key(socket_id))
            pipe.srem(self._user_key(user_id), socket_id)
            await pipe.execute()

    async def get_sockets(self, user_id: str) -> set[str]:
        return await r.smembers(self._user_key(user_id))  # pyright: ignore[reportReturnType]

    async def get_user_by_socket(self, socket_id: str) -> str | None:
        return await r.get(self._socket_key(socket_id)) # pyright: ignore[reportReturnType]


UserWS = UserWSTp()