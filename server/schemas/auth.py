# schemas/auth.py
from __future__ import annotations

import uuid
from pydantic import BaseModel


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    device_id: uuid.UUID
    token_type: str = "bearer"


class RequestCodeIn(BaseModel):
    email: str


class VerifyCodeIn(BaseModel):
    email: str
    code: str


class RefreshIn(BaseModel):
    refresh_token: str
    device_id: uuid.UUID          # ← было str


class LogoutIn(BaseModel):
    device_id: uuid.UUID          # ← было str


class StatusOut(BaseModel):
    status: str