# routes/auth.py
import uuid

from fastapi import APIRouter

from schemas.auth import TokenResponse,VerifyCodeIn,StatusOut,RequestCodeIn,RefreshIn,LogoutIn
from services.auth import AuthService

router = APIRouter()
_svc = AuthService()




@router.post("/login", response_model=StatusOut)
async def request_code(payload: RequestCodeIn):
    await _svc.request_login_code(payload.email)
    return StatusOut(status="code_sent")


@router.post("/verify", response_model=TokenResponse)
async def verify_code(payload: VerifyCodeIn):
    return await _svc.verify_code(payload.email, payload.code)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshIn):
    return await _svc.refresh(payload.refresh_token, payload.device_id)


@router.post("/logout", response_model=StatusOut)
async def logout(payload: LogoutIn):
    await _svc.logout(payload.device_id)
    return StatusOut(status="logged_out")