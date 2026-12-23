# routes/users.py
import uuid

from fastapi import APIRouter, Depends, Query

from storage import UserRole
from schemas.actor import Actor
from schemas.user import UserCreate, UserUpdate,UserOut,UsersListResponse,UserOutUnion
from core.deps import get_current_actor, require_roles
from services.users import UserService

router = APIRouter()


@router.get("/me", response_model=UserOutUnion)
async def get_me(actor: Actor = Depends(get_current_actor)):
    return await UserService.get_me(actor)

@router.patch("/me", response_model=UserOutUnion)
async def update_me(
    data: dict,
    actor: Actor = Depends(get_current_actor),
):
    return await UserService.update_self(actor, data)

@router.post("/", response_model=UserOutUnion)
@require_roles(UserRole.MODERATOR)
async def create_user(
    data: UserCreate,
    actor: Actor = Depends(get_current_actor),
):
    return await UserService.create_user(data)


@router.get("/", response_model=UsersListResponse)
async def get_users(
    role: str | None = None,
    q: str | None = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
):
    filters = {}
    if role:
        filters["role"] = role
    if q:
        filters["q"] = q
    return await UserService.get_users(filters, page, limit)


@router.get("/{user_id}", response_model=UserOutUnion)
async def get_user_by_id(
    user_id: uuid.UUID,
    actor: Actor = Depends(get_current_actor),
):
    return await UserService.get_user_by_id(user_id)


@router.patch("/{user_id}", response_model=UserOutUnion)
@require_roles(UserRole.MODERATOR)
async def update_user(
    user_id: uuid.UUID,
    data: UserUpdate,
    actor: Actor = Depends(get_current_actor),
):
    return await UserService.update_user(user_id, data.model_dump(exclude_unset=True))


@router.delete("/{user_id}", status_code=204)
@require_roles(UserRole.MODERATOR)
async def delete_user(
    user_id: uuid.UUID,
    actor: Actor = Depends(get_current_actor),
):
    await UserService.delete_user(user_id)