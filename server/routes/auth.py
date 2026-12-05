# server/routes/auth.py
import uuid

from fastapi import APIRouter
from pydantic import BaseModel

from services.auth import AuthService

router = APIRouter()
_svc = AuthService()   # без состояния, ок как модульный синглтон


class RequestCodeIn(BaseModel):
    email: str


class VerifyCodeIn(BaseModel):
    email: str
    code: str


class RefreshIn(BaseModel):
    refresh_token: str
    device_id: str


class LogoutIn(BaseModel):
    device_id: str


@router.post("/login")
async def request_code(payload: RequestCodeIn):
    await _svc.request_login_code(payload.email)
    return {"status": "code_sent"}


@router.post("/verify")
async def verify_code(payload: VerifyCodeIn):
    return await _svc.verify_code(payload.email, payload.code)


@router.post("/refresh")
async def refresh(payload: RefreshIn):
    return await _svc.refresh(payload.refresh_token, uuid.UUID(payload.device_id))


@router.post("/logout")
async def logout(payload: LogoutIn):
    await _svc.logout(uuid.UUID(payload.device_id))
    return {"status": "logged_out"}