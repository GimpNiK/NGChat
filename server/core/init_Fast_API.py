from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import asyncio
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
from config import settings
import asyncio

from services.errors import (
    DomainError, NotFoundError, ForbiddenError, ValidationError, ConflictError,
)
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):
    from storage import create_db_orm,recreate_db_orm, run_ws_server,close_db_orm
    from core.generate_data import create_test_users

    await recreate_db_orm()
    await create_test_users()
    ws_server,ws_server_clenup_local_sockets = await run_ws_server()

    yield

    await close_db_orm()
    ws_server.cancel()
    ws_server_clenup_local_sockets.cancel()
    try:
        await ws_server
    except asyncio.CancelledError:
        pass



app = FastAPI(title="TulSU NGChat — API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],  # Должен точно совпадать с адресом в браузере
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_STATUS = {
    NotFoundError: 404,
    ForbiddenError: 403,
    ValidationError: 422,
    ConflictError: 409,
}


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError):
    code = next((c for cls, c in _STATUS.items() if isinstance(exc, cls)), 500)
    return JSONResponse(status_code=code, content={"detail": str(exc) or exc.__class__.__name__})

from routes import auth, users, chats, messages, search, broadcasts, ws

app.include_router(auth.router,        prefix="/api/auth",       tags=["auth"])
app.include_router(users.router,       prefix="/api/users",      tags=["users"])
app.include_router(chats.router,       prefix="/api/chats",      tags=["chats"])
app.include_router(messages.router,    prefix="/api/messages",   tags=["messages"])
app.include_router(search.router,      prefix="/api/search",     tags=["search"])
app.include_router(broadcasts.router,  prefix="/api/broadcasts", tags=["broadcasts"])
app.include_router(ws.router)
#app.include_router(ws.router,          tags=["ws"])
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=[settings.FRONTEND_URL],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# app.include_router(auth.router,        prefix="/api/auth",       tags=["auth"])
# app.include_router(users.router,       prefix="/api/users",      tags=["users"])
# app.include_router(chats.router,       prefix="/api/chats",      tags=["chats"])
# app.include_router(messages.router,    prefix="/api/messages",   tags=["messages"])
# app.include_router(broadcasts.router,  prefix="/api/broadcasts", tags=["broadcasts"])
# app.include_router(search.router,      prefix="/api/search",     tags=["search"])
# app.include_router(ws_messages.router, tags=["ws"])              # ← без prefix, путь /ws