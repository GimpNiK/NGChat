import uuid
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, func
from models import User, Credential, UserRole
from schemas.actor import Actor
from schemas.user import UserCreate, ROLE_UPDATE_MAP
from services.errors import NotFoundError, ValidationError
from services.events import EventPublisher
from security import hasher


class UserServiceTp:
    events = EventPublisher

    async def get_me(self, actor: Actor) -> dict:
        from models import get_db
        async with get_db() as s:
            user = await s.get(User, actor.user_id)
            if not user:
                raise NotFoundError("user not found")
            return self._to_schema(user).model_dump()

    async def create_user(self, data: UserCreate) -> User:
        from models import get_db
        async with get_db() as s:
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
            self.events.user_updated(user.id, "created", list(data.model_dump().keys()))
            return user

    async def update_user(self, user_id: uuid.UUID, data: dict) -> User:
        from models import get_db
        async with get_db() as s:
            user = await s.get(User, user_id)
            if not user:
                raise NotFoundError("user not found")
            schema_cls = ROLE_UPDATE_MAP.get(user.role.value)
            if not schema_cls:
                raise ValidationError("role not editable")
            validated = schema_cls(**data)
            for key, value in validated.model_dump(exclude_unset=True).items():
                setattr(user, key, value)
            user.updated_at = datetime.now(timezone.utc)
            await s.flush()
            self.events.user_updated(user.id, "updated", list(validated.model_dump(exclude_unset=True).keys()))
            return user

    async def delete_user(self, user_id: uuid.UUID) -> None:
        from models import get_db
        async with get_db() as s:
            user = await s.get(User, user_id)
            if not user:
                raise NotFoundError("user not found")
            user.is_active = False
            await s.flush()
            self.events.user_updated(user.id, "deleted", ["is_active"])

    async def get_users(self, filters: dict, page: int, limit: int):
        from models import get_db
        async with get_db() as s:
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
            return [self._to_schema(u).model_dump() for u in rows], total

    async def get_user_by_id(self, user_id: uuid.UUID) -> dict:
        from models import get_db
        async with get_db() as s:
            user = await s.get(User, user_id)
            if not user or not user.is_active:
                raise NotFoundError("user not found")
            return self._to_schema(user).model_dump()

    async def issue_one_time_credentials(self, user_id: uuid.UUID, ttl: int | None) -> dict:
        from models import get_db
        async with get_db() as s:
            user = await s.get(User, user_id)
            if not user:
                raise NotFoundError("user not found")
            login = f"u{user.id.hex[:12]}"
            password = f"temp_{uuid.uuid4().hex[:8]}"
            expires = datetime.now(timezone.utc) + timedelta(hours=ttl or 24)
            cred = Credential(
                user_id=user.id,
                login=login,
                password_hash=hasher.hash(password),
                is_one_time=True,
                must_change_password=True,
                expires_at=expires,
            )
            s.add(cred)
            await s.flush()
            self.events.credentials_issued(user.id, expires)
            return {"login": login, "password": password, "expires_at": expires}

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