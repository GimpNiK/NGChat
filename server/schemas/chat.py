import uuid
from typing import Literal, Union, Annotated
from pydantic import BaseModel, Field, ConfigDict

# ---------- Создание чата ----------
class ChatCreate(BaseModel):
    type: Literal["DM", "CLASS", "CUSTOM"]
    title: str | None = None
    group_name: str | None = None
    member_ids: list[str] = Field(min_length=1)

# ---------- Обновление чата ----------
class ChatUpdate(BaseModel):
    title: str | None = None
    group_name: str | None = None

# ---------- Добавление участника ----------
class AddMemberIn(BaseModel):
    user_id: str
    role: Literal["MEMBER", "OWNER", "ADMIN"] = "MEMBER"