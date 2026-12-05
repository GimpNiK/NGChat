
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
    socket_id = await _ws.create(user_id, ws)

    # 3. Цикл: ping/pong
    try:
        while True:
            data = await ws.receive_text()
            if data == "ping":
                await _ws.db.expire(f"ws:socket:{socket_id}", _ws.SOCKET_TTL)
                await _ws.db.expire(f"ws:user:{user_id}", _ws.SOCKET_TTL)
                await ws.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        await _ws.disconnectBySocket(socket_id)