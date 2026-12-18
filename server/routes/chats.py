# routes/chats.py
import uuid

from fastapi import APIRouter, Depends, Query

from storage import UserRole
from schemas.actor import Actor
from schemas.chat import (
    ChatCreate, ChatUpdate, AddMemberIn,
    ChatCard, ChatsListResponse, ChatMemberOut, ChatMembersResponse,
)
from core.deps import get_current_actor, require_roles
from services.chats import ChatService

router = APIRouter()


@router.post("/", response_model=ChatCard)
async def create_chat(
    data: ChatCreate,
    actor: Actor = Depends(get_current_actor),
):
    return await ChatService.create_chat(
        actor, data.type, data.title, data.group_name, data.member_ids,
    )


@router.patch("/{chat_id}", response_model=ChatCard)
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER)
async def update_chat(
    chat_id: uuid.UUID,
    data: ChatUpdate,
    actor: Actor = Depends(get_current_actor),
):
    return await ChatService.update_chat(
        actor, chat_id, data.model_dump(exclude_unset=True),
    )


@router.get("/", response_model=ChatsListResponse)
async def get_chats(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
):
    return await ChatService.get_chats(actor, page, limit)


@router.get("/{chat_id}", response_model=ChatCard)
async def get_chat_by_id(
    chat_id: uuid.UUID,
    actor: Actor = Depends(get_current_actor),
):
    return await ChatService.get_chat_by_id(actor, chat_id)


@router.get("/{chat_id}/members", response_model=ChatMembersResponse)
async def get_chat_members(
    chat_id: uuid.UUID,
    actor: Actor = Depends(get_current_actor),
):
    return await ChatService.get_chat_members(actor, chat_id)


@router.post("/{chat_id}/members", response_model=ChatMemberOut)
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER)
async def add_chat_member(
    chat_id: uuid.UUID,
    data: AddMemberIn,
    actor: Actor = Depends(get_current_actor),
):
    return await ChatService.add_chat_member(
        actor, chat_id, data.user_id, data.role,
    )


@router.post("/{chat_id}/leave", status_code=204)
async def leave_chat(
    chat_id: uuid.UUID,
    actor: Actor = Depends(get_current_actor),
):
    await ChatService.leave_chat(actor, chat_id)


@router.delete("/{chat_id}/members/{user_id}", status_code=204)
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.SYSTEM)
async def remove_chat_member(
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
    actor: Actor = Depends(get_current_actor),
):
    await ChatService.remove_chat_member(actor, chat_id, user_id)


@router.delete("/{chat_id}", status_code=204)
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.SYSTEM)
async def delete_chat(
    chat_id: uuid.UUID,
    actor: Actor = Depends(get_current_actor),
):
    await ChatService.delete_chat(actor, chat_id)