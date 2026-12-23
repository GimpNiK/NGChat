import uuid
from typing import Literal, Union, Annotated
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
# ---------- Базовые ----------

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    role: str
    full_name: str
    last_seen_at: datetime | None = None
    is_active: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None
class StudentOut(UserOut):
    role: Literal["STUDENT"] = "STUDENT"
    group_name: str | None = None
    grade_book: str | None = None
    email: str | None = None
    phone: str | None = None

class TeacherOut(UserOut):
    role: Literal["TEACHER"] = "TEACHER"
    position: str | None = None
    email: str | None = None
    phone: str | None = None

class SuperTeacherOut(UserOut):
    role: Literal["SUPER_TEACHER"] = "SUPER_TEACHER"
    email: str | None = None
    phone: str | None = None

class ModeratorOut(UserOut):
    role: Literal["MODERATOR"] = "MODERATOR"
    phone: str | None = None
    email: str | None = None

# ---------- Создание ----------
class StudentCreate(BaseModel):
    role: Literal["STUDENT"]
    full_name: str = Field(min_length=1)
    group_name: str | None = None
    grade_book: str | None = None
    email: str | None = None
    phone: str | None = None

class TeacherCreate(BaseModel):
    role: Literal["TEACHER"]
    full_name: str = Field(min_length=1)
    position: str | None = None
    email: str | None = None
    phone: str | None = None

class SuperTeacherCreate(BaseModel):
    role: Literal["SUPER_TEACHER"]
    full_name: str = Field(min_length=1)
    email: str | None = None
    phone: str | None = None

class ModeratorCreate(BaseModel):
    role: Literal["MODERATOR"]
    full_name: str = Field(min_length=1)
    phone: str | None = None
    email: str | None = None

UserCreate = Annotated[
    Union[StudentCreate, TeacherCreate, SuperTeacherCreate, ModeratorCreate],
    Field(discriminator="role"),
]

# ---------- Обновление (только разрешённые поля) ----------
class StudentUpdate(BaseModel):
    full_name: str | None = None
    group_name: str | None = None
    grade_book: str | None = None
    email: str | None = None
    phone: str | None = None

class TeacherUpdate(BaseModel):
    full_name: str | None = None
    position: str | None = None
    email: str | None = None
    phone: str | None = None

class SuperTeacherUpdate(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None

class ModeratorUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    email: str | None = None

# schemas/user.py (добавить в конец)

# class UsersListResponse(BaseModel):
#     items: list[UserOut]
#     total: int
#     page: int
#     limit: int


# Для PATCH /users/{id} — принимаем dict и валидируем в сервисе через ROLE_UPDATE_MAP,
# но если хочется Pydantic на входе — можно так (без дискриминатора, т.к. role не в теле):
class UserUpdate(BaseModel):
    full_name: str | None = None
    group_name: str | None = None
    grade_book: str | None = None
    position: str | None = None
    email: str | None = None
    phone: str | None = None



ROLE_UPDATE_MAP = {
    "STUDENT":       StudentUpdate,
    "TEACHER":       TeacherUpdate,
    "SUPER_TEACHER": SuperTeacherUpdate,
    "MODERATOR":     ModeratorUpdate,
}
# ---------- Смена роли модератором ----------
class RoleChangeIn(BaseModel):
    role: Literal["STUDENT", "TEACHER", "SUPER_TEACHER", "MODERATOR"]


# ---------- Самостоятельное редактирование ----------
class StudentSelfUpdate(BaseModel):
    """Студент: всё, кроме full_name и group_name."""
    grade_book: str | None = None
    email: str | None = None
    phone: str | None = None


class TeacherSelfUpdate(BaseModel):
    """Преподаватель: всё, кроме full_name."""
    position: str | None = None
    email: str | None = None
    phone: str | None = None


class SuperTeacherSelfUpdate(BaseModel):
    email: str | None = None
    phone: str | None = None


class ModeratorSelfUpdate(BaseModel):
    email: str | None = None
    phone: str | None = None


from typing import Annotated, Union
from pydantic import Field


# ---------- Union для ответов (дискриминатор по role) ----------
UserOutUnion = Annotated[
    Union[StudentOut, TeacherOut, SuperTeacherOut, ModeratorOut],
    Field(discriminator="role"),
]
class UsersListResponse(BaseModel):
    items: list[UserOutUnion]   # ← стало
    total: int
    page: int
    limit: int
SELF_UPDATE_MAP = {
    "STUDENT":       StudentSelfUpdate,
    "TEACHER":       TeacherSelfUpdate,
    "SUPER_TEACHER": SuperTeacherSelfUpdate,
    "MODERATOR":     ModeratorSelfUpdate,
}