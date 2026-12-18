# schemas/search.py
from __future__ import annotations

import uuid
from typing import Optional

from pydantic import BaseModel

from schemas.chat import ChatCard
from schemas.user import UserOut


class UserShort(BaseModel):
    id: uuid.UUID
    full_name: str
    role: str


class SearchResponse(BaseModel):
    users: list[UserShort]
    chats: list[ChatCard]