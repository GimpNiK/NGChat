# routes/broadcasts.py
import uuid

from fastapi import APIRouter, Depends, Query

from storage import UserRole
from schemas.actor import Actor
from schemas.broadcast import (
    BroadcastGroupCreate, BroadcastGroupOut,
    BroadcastGroupsResponse, BroadcastSentResponse,
)
from core.deps import get_current_actor, require_roles
from services.broadcasts import BroadcastService

router = APIRouter()


@router.get("/groups", response_model=BroadcastGroupsResponse)
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.MODERATOR)
async def get_broadcast_groups(
    page: int = Query(1, ge=1),
    limit: int = Query(100, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
):
    return await BroadcastService.get_broadcast_groups(actor, page, limit)


@router.post("/groups", response_model=BroadcastGroupOut)
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.MODERATOR)
async def create_broadcast_group(
    data: BroadcastGroupCreate,
    actor: Actor = Depends(get_current_actor),
):
    return await BroadcastService.create_broadcast_group(actor, data)


@router.delete("/groups/{group_id}", status_code=204)
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.MODERATOR)
async def delete_broadcast_group(
    group_id: uuid.UUID,
    actor: Actor = Depends(get_current_actor),
):
    await BroadcastService.delete_broadcast_group(actor, group_id)


# @router.post("/send", response_model=BroadcastSentResponse)
# @require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.MODERATOR)
# async def send_broadcast(
#     target: dict,
#     text: str,
#     actor: Actor = Depends(get_current_actor),
# ):
#     return await BroadcastService.send_broadcast(actor, target, text)

from pydantic import BaseModel

class BroadcastSendIn(BaseModel):
    target: dict
    text: str

@router.post("/send", response_model=BroadcastSentResponse)
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.MODERATOR)
async def send_broadcast(
    data: BroadcastSendIn,
    actor: Actor = Depends(get_current_actor),
):
    return await BroadcastService.send_broadcast(actor, data.target, data.text)