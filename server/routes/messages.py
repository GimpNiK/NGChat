import uuid
from fastapi import APIRouter, Depends, Query
from schemas.actor import Actor
from schemas.message import MessageCreate, ReplyCreate, MarkReadIn
from core.deps import get_current_actor
from services.messages import MessageService

router = APIRouter()

@router.post("/")
async def send_message(data: MessageCreate, actor: Actor = Depends(get_current_actor)):
    msg = await MessageService.send_message(
        actor, uuid.UUID(data.chat_id), data.text, data.idempotency_key
    )
    return {"id": str(msg.id), "chat_id": str(msg.chat_id), "created_at": msg.created_at.isoformat()}

@router.post("/reply")
async def reply_message(data: ReplyCreate, actor: Actor = Depends(get_current_actor)):
    msg = await MessageService.reply_message(
        actor, uuid.UUID(data.chat_id), uuid.UUID(data.reply_to_id), data.text
    )
    return {"id": str(msg.id), "chat_id": str(msg.chat_id), "reply_to_id": str(msg.reply_to_id)}

@router.delete("/{message_id}")
async def delete_message(message_id: uuid.UUID, actor: Actor = Depends(get_current_actor)):
    await MessageService.delete_message(actor, message_id)
    return {"status": "deleted"}

@router.get("/chat/{chat_id}")
async def get_messages(
    chat_id: uuid.UUID,
    before_id: str | None = None,
    limit: int = Query(50, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
):
    items, has_more = await MessageService.get_messages(actor, chat_id, before_id, limit)
    return {"items": items, "has_more": has_more}

@router.get("/{message_id}/status")
async def get_message_status(message_id: uuid.UUID, actor: Actor = Depends(get_current_actor)):
    return await MessageService.get_message_status(actor, message_id)

@router.post("/read")
async def mark_chat_read(data: MarkReadIn, actor: Actor = Depends(get_current_actor)):
    count = await MessageService.mark_chat_read(
        actor, uuid.UUID(data.chat_id), data.up_to_message_id
    )
    return {"marked": count}