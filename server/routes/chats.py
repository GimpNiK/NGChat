import uuid
from fastapi import APIRouter, Depends, Query
from storage import UserRole
from schemas.actor import Actor
from schemas.chat import ChatCreate, ChatUpdate, AddMemberIn
from core.deps import get_current_actor, require_roles
from services.chats import ChatService


router = APIRouter()

@router.post("/")
async def create_chat(data: ChatCreate, actor: Actor = Depends(get_current_actor)):
    # ЛС могут создавать все, CLASS/CUSTOM только преподаватели/деканат
    # if data.type != "DM" and actor.role not in (UserRole.TEACHER, UserRole.SUPER_TEACHER):
        # raise ForbiddenError("only teachers or deans can create CLASS/CUSTOM chats")
    
    chat = await ChatService.create_chat(actor, data.type, data.title, data.group_name, data.member_ids)
    return {"id": str(chat.id), "type": chat.type.value, "title": chat.title}

@router.patch("/{chat_id}")
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER)
async def update_chat(chat_id: uuid.UUID, data: ChatUpdate, actor: Actor = Depends(get_current_actor)):
    chat = await ChatService.update_chat(chat_id, data.model_dump(exclude_unset=True))
    return {"id": str(chat.id)}

@router.get("/")
async def get_chats(
    page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
):
    items, total = await ChatService.get_chats(actor, page, limit)
    return {"items": items, "total": total}

@router.get("/{chat_id}")
async def get_chat_by_id(chat_id: uuid.UUID, actor: Actor = Depends(get_current_actor)):
    return await ChatService.get_chat_by_id(actor,chat_id)

@router.get("/{chat_id}/members")
async def get_chat_members(chat_id: uuid.UUID, actor: Actor = Depends(get_current_actor)):
    return await ChatService.get_chat_members(chat_id)

@router.post("/{chat_id}/members")
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER)
async def add_chat_member(chat_id: uuid.UUID, data: AddMemberIn, actor: Actor = Depends(get_current_actor)):
    member = await ChatService.add_chat_member(chat_id, uuid.UUID(data.user_id), data.role)
    return {"user_id": str(member.user_id), "role": member.role.value}

@router.post("/{chat_id}/leave")
async def leave_chat(chat_id: uuid.UUID, actor: Actor = Depends(get_current_actor)):
    await ChatService.leave_chat(actor, chat_id)
    return {"status": "left"}

@router.delete("/{chat_id}/members/{user_id}")
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.SYSTEM)
async def remove_chat_member(chat_id: uuid.UUID, user_id: uuid.UUID, actor: Actor = Depends(get_current_actor)):
    await ChatService.remove_chat_member(chat_id, user_id)
    return {"status": "removed"}

@router.delete("/{chat_id}")
@require_roles(UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.SYSTEM)
async def delete_chat(chat_id: uuid.UUID, actor: Actor = Depends(get_current_actor)):
    await ChatService.delete_chat(chat_id)
    return {"status": "deleted"}