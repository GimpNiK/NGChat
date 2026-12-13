# server/services/auth.py
from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select

from storage.db_orm import RefreshToken, User, UserRole
from storage import get_db_orm,redis
from schemas.actor import Actor
from core.security import (
    hasher, create_access_token, create_refresh_token,
    decode_token, hash_refresh_token,
)
from services.errors import (
    ForbiddenError, NotFoundError, ValidationError,
)
from config import settings
import core.mailer as mailer


class AuthService:
    CODE_TTL_SEC = settings.CODE_TTL_SEC
    REFRESH_TTL_DAYS = settings.REFRESH_TTL_DAYS

    # ---------- Шаг 1: запросить код ----------

    async def request_login_code(self, email: str) -> None:
        email = email.lower().strip()
        async with get_db_orm() as s:
            user = await s.scalar(
                select(User).where(User.email == email, User.is_active == True)
            )
            if not user:
                return   # не раскрываем, есть ли email

            code = f"{secrets.randbelow(1_000_000):06d}"
            key = f"login_code:{user.id}"
            await redis.setex(key, self.CODE_TTL_SEC, hasher.hash(code))
            email_to = user.email
            if email_to is None:
                print(f"У user_id: {user.id} не указана почту, в связи с этим нельзя отправить одноразовый код.")
            else:
                mailer.send_login_code(email_to, code)

    # ---------- Шаг 2: проверить код ----------

    async def verify_code(self, email: str, code: str) -> dict:
    
        email = email.lower().strip()
        async with get_db_orm() as s:
            user = await s.scalar(
                select(User).where(User.email == email, User.is_active == True)
            )
            if not user:
                raise ForbiddenError("invalid code")
            if not settings.MODE_IS_DEBUG:
                key = f"login_code:{user.id}"
                code_hash = await redis.get(key)
                if not code_hash:
                    raise ForbiddenError("code expired")
                if isinstance(code_hash, bytes):
                    code_hash = code_hash.decode()

                if not hasher.verify(code, code_hash):
                    raise ForbiddenError("invalid code")

                # одноразовость: удаляем ключ
                await redis.delete(key)

            return await self._issue_tokens(s, user, device_id=None)

    # ---------- refresh / logout ----------

    async def refresh(self, refresh_raw: str, device_id: uuid.UUID) -> dict:
        token_hash = hash_refresh_token(refresh_raw)
        async with get_db_orm() as s:
            row = await s.scalar(
                select(RefreshToken).where(
                    RefreshToken.device_id == device_id,
                    RefreshToken.token_hash == token_hash,
                )
            )
            if not row:
                raise ForbiddenError("invalid refresh token")
            if row.expires_at < datetime.now(timezone.utc):
                await s.delete(row)
                raise ForbiddenError("refresh token expired")
            user = await s.get(User, row.user_id)
            if not user or not user.is_active:
                raise ForbiddenError("user inactive")
            await s.delete(row)
            return await self._issue_tokens(s, user, device_id)

    async def logout(self, device_id: uuid.UUID) -> None:
        async with get_db_orm() as s:
            await s.execute(
                delete(RefreshToken).where(RefreshToken.device_id == device_id)
            )

    # ---------- внутреннее ----------

    async def _issue_tokens(self, s, user: User, device_id: uuid.UUID | None) -> dict:
        access = create_access_token(user.id, user.role.value)
        refresh_raw, refresh_hash = create_refresh_token()
        if device_id is None:
            device_id = uuid.uuid4()
        await s.execute(delete(RefreshToken).where(RefreshToken.device_id == device_id))
        s.add(RefreshToken(
            device_id=device_id,
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(days=self.REFRESH_TTL_DAYS),
        ))
        return {
            "access_token": access,
            "refresh_token": refresh_raw,
            "device_id": str(device_id),
            "token_type": "bearer",
        }