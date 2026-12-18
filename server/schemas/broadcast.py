# schemas/broadcast.py
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class BroadcastGroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    targets_count: int
    created_at: datetime


class BroadcastGroupsResponse(BaseModel):
    items: list[BroadcastGroupOut]
    total: int
    page: int
    limit: int


class BroadcastSentResponse(BaseModel):
    status: str
    broadcast_id: uuid.UUID


class BroadcastTargetIn(BaseModel):
    type: str          # "CHAT" | "USER"
    id: uuid.UUID


class BroadcastGroupCreate(BaseModel):
    title: str
    targets: list[BroadcastTargetIn]