# schemas/chat.py
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict,Field


class LastMessageShort(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    text: str
    created_at: datetime


class ChatCard(BaseModel):
    """Карточка чата для GET /chats и GET /chats/{id}."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: str
    title: Optional[str] = None
    last_message: Optional[LastMessageShort] = None
    unread: int = 0


class ChatsListResponse(BaseModel):
    items: list[ChatCard]
    total: int
    page: int
    limit: int


class ChatMemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    role: str
    joined_at: datetime


class ChatMembersResponse(BaseModel):
    items: list[ChatMemberOut]

# schemas/chat.py (добавить)

from typing import Literal


class ChatCreate(BaseModel):
    type: Literal["DM", "CLASS", "CUSTOM"]
    title: str | None = None
    group_name: str | None = None
    member_ids: list[uuid.UUID] = Field(default_factory=list)


class ChatUpdate(BaseModel):
    title: str | None = None
    group_name: str | None = None


class AddMemberIn(BaseModel):
    user_id: uuid.UUID
    role: Literal["MEMBER", "OWNER", "ADMIN"] = "MEMBER"