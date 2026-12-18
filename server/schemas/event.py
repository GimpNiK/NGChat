# schemas/ws_events.py
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field
from .message import MessageOut
import enum 

class UserStatus(enum.IntEnum):
    """Статус присутствия пользователя. Сериализуется как int (0/1)."""
    OFFLINE = 0
    ONLINE = 1

# ---------- базовое ----------

class WsEvent(BaseModel):
    """Базовый класс для всех WS-событий."""
    model_config = ConfigDict(
        extra="forbid",          # запрещаем лишние поля — контракт строгий
        populate_by_name=True,
    )
    type: str


# ---------- пользователи ----------

class WsUserStatusChanged(WsEvent):
    type: Literal["user.status_changed"] = "user.status_changed"
    user_id: uuid.UUID
    status: UserStatus
    last_seen_at: Optional[datetime] = None


class WsUserProfileUpdated(WsEvent):
    type: Literal["user.profile_updated"] = "user.profile_updated"
    user_id: uuid.UUID


# ---------- чаты (редкие — только id) ----------

class WsChatCreated(WsEvent):
    type: Literal["chat.created"] = "chat.created"
    chat_id: uuid.UUID


class WsChatUpdated(WsEvent):
    type: Literal["chat.updated"] = "chat.updated"
    chat_id: uuid.UUID


class WsChatMembersChanged(WsEvent):
    type: Literal["chat.members_changed"] = "chat.members_changed"
    chat_id: uuid.UUID


class WsChatDeleted(WsEvent):
    type: Literal["chat.deleted"] = "chat.deleted"
    chat_id: uuid.UUID


# ---------- сообщения (частые — с данными) ----------

class WsMessageNew(WsEvent):
    type: Literal["message.new"] = "message.new"
    chat_id: uuid.UUID
    message: MessageOut


class WsMessageEdited(WsEvent):
    type: Literal["message.edited"] = "message.edited"
    chat_id: uuid.UUID
    message_id: uuid.UUID
    text: str
    edited_at: datetime


class WsMessageDeleted(WsEvent):
    type: Literal["message.deleted"] = "message.deleted"
    chat_id: uuid.UUID
    message_id: uuid.UUID


class WsMessageRead(WsEvent):
    type: Literal["message.read"] = "message.read"
    chat_id: uuid.UUID
    message_id: uuid.UUID
    user_id: uuid.UUID


# ---------- реестр для документации ----------

WS_EVENT_MODELS: list[type[WsEvent]] = [
    WsUserStatusChanged,
    WsUserProfileUpdated,
    WsChatCreated,
    WsChatUpdated,
    WsChatMembersChanged,
    WsChatDeleted,
    WsMessageNew,
    WsMessageEdited,
    WsMessageDeleted,
    WsMessageRead,
]