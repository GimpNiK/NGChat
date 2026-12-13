import uuid
from fastapi import APIRouter, Depends, Query
from storage import UserRole
from schemas.actor import Actor
from core.deps import get_current_actor, require_roles
from services.broadcasts import BroadcastService

router = APIRouter()

@router.get("/groups")
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.MODERATOR)
async def get_broadcast_groups(
    page: int = Query(1, ge=1),
    limit: int = Query(100, ge=1, le=100),
    actor: Actor = Depends(get_current_actor)
):
    items, total = await BroadcastService.get_broadcast_groups(actor, page, limit)
    return {"items": items, "total": total}

@router.post("/groups")
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.MODERATOR)
async def create_broadcast_group(
    data: dict, # Лучше использовать Pydantic схему, но для MVP dict
    actor: Actor = Depends(get_current_actor)
):
    group = await BroadcastService.create_broadcast_group(
        actor, 
        data.get("title", ""), 
        data.get("targets", [])
    )
    return {"id": str(group.id), "title": group.title}

@router.delete("/groups/{group_id}")
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.MODERATOR)
async def delete_broadcast_group(
    group_id: uuid.UUID,
    actor: Actor = Depends(get_current_actor)
):
    await BroadcastService.delete_broadcast_group(actor, group_id)
    return {"status": "deleted"}

@router.post("/send")
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.MODERATOR)
async def send_broadcast(
    data: dict,
    actor: Actor = Depends(get_current_actor)
):
    result = await BroadcastService.send_broadcast(
        actor,
        data.get("target", {}),
        data.get("text", "")
    )
    return result