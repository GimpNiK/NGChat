import uuid
from datetime import datetime, timezone
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from models import User, Credential, UserRole
from errors import NotFoundError, ForbiddenError, ValidationError, ConflictError
from auth_context import Actor
from events import EventPublisher

class UserService:
    FIELD_MAP = {
        UserRole.STUDENT:       {"full_name", "group_name", "grade_book", "email", "phone"},
        UserRole.TEACHER:       {"full_name", "position", "email", "phone"},
        UserRole.SUPER_TEACHER: {"full_name", "email", "phone"},
        UserRole.MODERATOR:     {"full_name", "phone"},
    }

    def __init__(self, session: Session, events: EventPublisher, password_hasher):
        self.s = session
        self.events = events
        self.hasher = password_hasher

    def _require_moderator(self, actor: Actor):
        if actor.role != UserRole.MODERATOR:
            raise ForbiddenError("moderator only")

    def _visible_fields(self, actor: Actor, target: User) -> set[str]:
        if actor.role in (UserRole.SUPER_TEACHER, UserRole.MODERATOR):
            return set(self.FIELD_MAP[target.role])
        if actor.role == UserRole.TEACHER:
            fields = set(self.FIELD_MAP[target.role])
            if target.role == UserRole.STUDENT:
                fields.discard("phone")
            return fields
        # STUDENT
        if target.role == UserRole.STUDENT:
            return {"full_name", "group_name"}
        if target.role == UserRole.TEACHER:
            return {"full_name", "position"}
        return {"full_name"}

    def _project(self, actor: Actor, user: User) -> dict:
        allowed = self._visible_fields(actor, user)
        data = {"id": str(user.id), "role": user.role.value, "last_seen_at": user.last_seen_at}
        for f in allowed:
            data[f] = getattr(user, f)
        return data

    def get_me(self, actor: Actor) -> dict:
        user = self.s.get(User, actor.user_id)
        if not user:
            raise NotFoundError("user not found")
        return self._project(actor, user)

    def create_user(self, actor: Actor, data: dict) -> User:
        self._require_moderator(actor)
        role = UserRole(data["role"])
        if role == UserRole.SYSTEM:
            raise ValidationError("cannot create SYSTEM")
        self._validate_payload(role, data)
        user = User(
            role=role,
            full_name=data["full_name"],
            group_name=data.get("group_name"),
            grade_book=data.get("grade_book"),
            position=data.get("position"),
            email=data.get("email"),
            phone=data.get("phone"),
        )
        self.s.add(user)
        self.s.commit()
        self.events.user_updated(user.id, "created", list(data.keys()))
        return user

    def update_user(self, actor: Actor, user_id: uuid.UUID, data: dict) -> User:
        self._require_moderator(actor)
        user = self.s.get(User, user_id)
        if not user:
            raise NotFoundError("user not found")
        allowed = self.FIELD_MAP[user.role]
        for key, value in data.items():
            if key not in allowed:
                raise ForbiddenError(f"field {key} not editable")
            setattr(user, key, value)
        user.updated_at = datetime.now(timezone.utc)
        self.s.commit()
        self.events.user_updated(user.id, "updated", list(data.keys()))
        return user

    def delete_user(self, actor: Actor, user_id: uuid.UUID) -> None:
        self._require_moderator(actor)
        user = self.s.get(User, user_id)
        if not user:
            raise NotFoundError("user not found")
        user.is_active = False
        self.s.commit()
        self.events.user_updated(user.id, "deleted", ["is_active"])

    def get_users(self, actor: Actor, filters: dict, page: int, limit: int):
        limit = min(max(limit, 1), 100)
        stmt = select(User).where(User.is_active == True)
        if "role" in filters:
            stmt = stmt.where(User.role == UserRole(filters["role"]))
        if "group_name" in filters:
            stmt = stmt.where(User.group_name == filters["group_name"])
        if "q" in filters:
            stmt = stmt.where(User.full_name.ilike(f"%{filters['q']}%"))
        total = self.s.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = self.s.scalars(stmt.order_by(User.full_name).offset((page - 1) * limit).limit(limit)).all()
        return [self._project(actor, u) for u in rows], total

    def get_user_by_id(self, actor: Actor, user_id: uuid.UUID) -> dict:
        user = self.s.get(User, user_id)
        if not user or not user.is_active:
            raise NotFoundError("user not found")
        return self._project(actor, user)

    def get_user_status(self, actor: Actor, user_id: uuid.UUID) -> dict:
        user = self.s.get(User, user_id)
        if not user:
            raise NotFoundError("user not found")
        return {"user_id": str(user_id), "last_seen_at": user.last_seen_at}

    def issue_one_time_credentials(self, actor: Actor, user_id: uuid.UUID, ttl: int | None) -> dict:
        self._require_moderator(actor)
        user = self.s.get(User, user_id)
        if not user:
            raise NotFoundError("user not found")
        login = f"u{user.id.hex[:12]}"
        password = self.hasher.generate()
        expires = datetime.now(timezone.utc) + __import__("datetime").timedelta(hours=ttl or 24)
        cred = Credential(
            user_id=user.id,
            login=login,
            password_hash=self.hasher.hash(password),
            is_one_time=True,
            must_change_password=True,
            expires_at=expires,
        )
        self.s.add(cred)
        self.s.commit()
        self.events.credentials_issued(user.id, expires)
        return {"login": login, "password": password, "expires_at": expires}

    def touch_last_seen(self, user_id: uuid.UUID) -> None:
        user = self.s.get(User, user_id)
        if not user:
            return
        user.last_seen_at = datetime.now(timezone.utc)
        self.s.commit()
        self.events.user_status_changed(user.id, "online", user.last_seen_at)

    def _validate_payload(self, role: UserRole, data: dict) -> None:
        if "full_name" not in data or not data["full_name"].strip():
            raise ValidationError("full_name required")
        allowed = self.FIELD_MAP[role]
        for key in data:
            if key in ("role", "full_name"):
                continue
            if key not in allowed:
                raise ValidationError(f"field {key} not allowed for {role.value}")