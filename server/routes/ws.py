# routes/ws.py
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from core.security import decode_token
from storage import WS
from storage.db_ram.ws_users import UserWS

router = APIRouter()


@router.websocket("/ws")
async def ws_endpoint(ws: WebSocket, token: str):
    # 1. JWT
    try:
        payload = decode_token(token)
        user_id = uuid.UUID(payload["sub"])
    except Exception:
        await ws.close(code=4001, reason="invalid token")
        return

    # 2. Регистрация
    await ws.accept()
    socket_id = await WS.connect(user_id, ws)

    # 3. Цикл: ping/pong
    try:
        while True:
            data = await ws.receive_text()
            if data == "ping":
                await UserWS.refresh_socket_ttl(str(user_id), socket_id)
                await ws.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        await WS.disconnectBySocket(socket_id)