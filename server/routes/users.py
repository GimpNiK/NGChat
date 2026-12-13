import uuid
from fastapi import APIRouter, Depends, Query
from storage import UserRole
from schemas.actor import Actor
from schemas.user import UserCreate
from core.deps import get_current_actor, require_roles
from services.users import UserService


router = APIRouter()




@router.get("/me")
async def get_me(actor: Actor = Depends(get_current_actor)):
    return await UserService.get_me(actor)


@router.post("/")
@require_roles(UserRole.MODERATOR)
async def create_user(data: UserCreate, actor: Actor = Depends(get_current_actor)):
    user = await UserService.create_user(data)
    return {"id": str(user.id), "role": user.role.value, "full_name": user.full_name}


@router.get("/")
async def get_users(
    role: str | None = None, q: str | None = None,
    page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
):
    filters = {}
    if role: filters["role"] = role
    if q:    filters["q"] = q
    items, total = await UserService.get_users(filters, page, limit)
    return {"items": items, "total": total}


@router.get("/{user_id}")
async def get_user_by_id(user_id: uuid.UUID, actor: Actor = Depends(get_current_actor)):
    return await UserService.get_user_by_id(user_id)


@router.patch("/{user_id}")
@require_roles(UserRole.MODERATOR)
async def update_user(user_id: uuid.UUID, data: dict, actor: Actor = Depends(get_current_actor)):
    user = await UserService.update_user(user_id, data)
    return {"id": str(user.id)}


@router.delete("/{user_id}")
@require_roles(UserRole.MODERATOR)
async def delete_user(user_id: uuid.UUID, actor: Actor = Depends(get_current_actor)):
    await UserService.delete_user(user_id)
    return {"status": "deleted"}


@router.post("/{user_id}/credentials")
@require_roles(UserRole.MODERATOR)
async def issue_creds(user_id: uuid.UUID, ttl: int = 24, actor: Actor = Depends(get_current_actor)):
    return await UserService.issue_one_time_credentials(user_id, ttl)