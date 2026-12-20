# schemas/message.py
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class MessageCreate(BaseModel):
    chat_id: uuid.UUID            # ← было str
    text: str = Field(min_length=1)
    idempotency_key: str | None = None


class ReplyCreate(BaseModel):
    chat_id: uuid.UUID            # ← было str
    reply_to_id: uuid.UUID        # ← было str
    text: str = Field(min_length=1)


class MarkReadIn(BaseModel):
    chat_id: uuid.UUID            # ← было str
    up_to_message_id: uuid.UUID | None = None


class MessageAttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    url: str
    mime: Optional[str] = None
    size: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    created_at: datetime

class RecipientStatusOut(BaseModel):
    user_id: uuid.UUID
    status: str
    
class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    chat_id: uuid.UUID
    author_id: uuid.UUID
    author_role: str
    reply_to_id: Optional[uuid.UUID] = None
    seq: int
    text: str
    status: str
    is_deleted: bool = False
    created_at: datetime
    edited_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None
    attachments: list[MessageAttachmentOut] = Field(default_factory=list)
    recipients: list["RecipientStatusOut"] = Field(default_factory=list)   # ← новое


class MessagesResponse(BaseModel):
    items: list[MessageOut]
    has_more: bool



class MessageStatusResponse(BaseModel):
    message_id: uuid.UUID
    status: str
    recipients: list[RecipientStatusOut]


class MarkReadResponse(BaseModel):
    marked: int

class MessageEditIn(BaseModel):
    text: str = Field(min_length=1)

