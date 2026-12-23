# services/users.py
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, func

from storage import get_db_orm
from storage.db_orm import User, UserRole
from schemas.actor import Actor
from schemas.user import UserCreate, ROLE_UPDATE_MAP,SELF_UPDATE_MAP,UsersListResponse, UserOut
from services.errors import NotFoundError, ValidationError
from services.events import EventPublisher


class UserServiceTp:
    events = EventPublisher

    async def get_me(self, actor: Actor) -> dict:
        async with get_db_orm() as s:
            user = await s.get(User, actor.user_id)
            if not user:
                raise NotFoundError("user not found")
            return self._to_schema(user).model_dump()

    async def create_user(self, data: UserCreate) -> User:
        async with get_db_orm() as s:
            if data.role == "SYSTEM":
                raise ValidationError("cannot create SYSTEM")
            user = User(
                role=UserRole(data.role),
                full_name=data.full_name,
                group_name=getattr(data, "group_name", None),
                grade_book=getattr(data, "grade_book", None),
                position=getattr(data, "position", None),
                email=getattr(data, "email", None),
                phone=getattr(data, "phone", None),
            )
            s.add(user)
            await s.flush()
            await self.events.user_updated(user.id)
            return user

    async def update_user(self, user_id: uuid.UUID, data: dict) -> User:
        async with get_db_orm() as s:
            user = await s.get(User, user_id)
            if not user:
                raise NotFoundError("user not found")

            # 1. Смена роли (если пришла)
            new_role = data.get("role")
            if new_role and new_role != user.role.value:
                if new_role == "SYSTEM":
                    raise ValidationError("cannot set SYSTEM")
                user.role = UserRole(new_role)

            # 2. Валидация остальных полей по НОВОЙ роли
            schema_cls = ROLE_UPDATE_MAP.get(user.role.value)
            if not schema_cls:
                raise ValidationError("role not editable")

            clean = {k: v for k, v in data.items() if k != "role"}
            validated = schema_cls(**clean)
            for key, value in validated.model_dump(exclude_unset=True).items():
                setattr(user, key, value)

            user.updated_at = datetime.now(timezone.utc)
            await s.flush()
            await self.events.user_updated(user.id)
            return user
    async def update_self(self, actor: Actor, data: dict) -> User:
        async with get_db_orm() as s:
            user = await s.get(User, actor.user_id)
            if not user or not user.is_active:
                raise NotFoundError("user not found")

            schema_cls = SELF_UPDATE_MAP.get(user.role.value)
            if not schema_cls:
                raise ValidationError("role not editable")

            validated = schema_cls(**data)
            for key, value in validated.model_dump(exclude_unset=True).items():
                setattr(user, key, value)

            user.updated_at = datetime.now(timezone.utc)
            await s.flush()
            await self.events.user_updated(user.id)
            return user
    async def delete_user(self, user_id: uuid.UUID) -> None:
        async with get_db_orm() as s:
            user = await s.get(User, user_id)
            if not user:
                raise NotFoundError("user not found")
            user.is_active = False
            await s.flush()
            await self.events.user_updated(user.id)

    async def get_users(self, filters: dict, page: int, limit: int) -> UsersListResponse:
        async with get_db_orm() as s:
            limit = min(max(limit, 1), 100)
            stmt = select(User).where(User.is_active == True)
            if "role" in filters:
                stmt = stmt.where(User.role == UserRole(filters["role"]))
            if "group_name" in filters:
                stmt = stmt.where(User.group_name == filters["group_name"])
            if "q" in filters:
                stmt = stmt.where(User.full_name.ilike(f"%{filters['q']}%"))
            total = await s.scalar(select(func.count()).select_from(stmt.subquery()))
            rows = (await s.scalars(
                stmt.order_by(User.full_name).offset((page - 1) * limit).limit(limit)
            )).all()
            return UsersListResponse(
                items=[self._to_schema(u) for u in rows],
                total=total or 0,
                page=page,
                limit=limit,)

    async def get_user_by_id(self, user_id: uuid.UUID) -> dict:
        async with get_db_orm() as s:
            user = await s.get(User, user_id)
            if not user or not user.is_active:
                raise NotFoundError("user not found")
            return self._to_schema(user).model_dump()

    def _to_schema(self, user: User):
        from schemas.user import (
            StudentOut, TeacherOut, SuperTeacherOut, ModeratorOut, UserOut,
        )
        mapping = {
            UserRole.STUDENT:       StudentOut,
            UserRole.TEACHER:       TeacherOut,
            UserRole.SUPER_TEACHER: SuperTeacherOut,
            UserRole.MODERATOR:     ModeratorOut,
        }
        cls = mapping.get(user.role, UserOut)
        return cls.model_validate(user)


UserService = UserServiceTp()