# server/deps.py
from __future__ import annotations

import functools
import uuid
from typing import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from storage import UserRole
from schemas.actor import Actor
from core.security import PasswordHasher, decode_token
from services.errors import ForbiddenError


_bearer = HTTPBearer(auto_error=False)


def get_current_actor(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> Actor:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(credentials.credentials)
        return Actor(
            user_id=uuid.UUID(payload["sub"]),
            role=UserRole(payload["role"]),
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_roles(*roles: UserRole):
    """Декоратор: проверяет роль actor ДО вызова функции.

    Использование:
        @router.post("/users")
        @require_roles(UserRole.MODERATOR)
        async def create_user(actor: Actor = Depends(get_current_actor), ...):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            actor = kwargs.get("actor")
            if actor is None:
                # fallback: найти actor в позиционных аргументах
                for a in args:
                    if isinstance(a, Actor):
                        actor = a
                        break
            if actor is None:
                raise ForbiddenError("actor not provided")
            if actor.role not in roles:
                raise ForbiddenError(f"role {actor.role.value} not allowed")
            return await func(*args, **kwargs)
        return wrapper
    return decorator