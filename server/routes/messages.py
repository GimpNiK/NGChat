# routes/messages.py
import uuid

from fastapi import APIRouter, Depends, Query

from schemas.actor import Actor
from schemas.message import (
    MessageCreate, ReplyCreate, MarkReadIn,
    MessageOut, MessagesResponse,
    MessageStatusResponse, MarkReadResponse,
)
from core.deps import get_current_actor
from services.messages import MessageService

router = APIRouter()


@router.post("/", response_model=MessageOut)
async def send_message(
    data: MessageCreate,
    actor: Actor = Depends(get_current_actor),
):
    return await MessageService.send_message(
        actor, data.chat_id, data.text, data.idempotency_key,
    )


@router.post("/reply", response_model=MessageOut)
async def reply_message(
    data: ReplyCreate,
    actor: Actor = Depends(get_current_actor),
):
    return await MessageService.reply_message(
        actor, data.chat_id, data.reply_to_id, data.text,
    )


@router.delete("/{message_id}", status_code=204)
async def delete_message(
    message_id: uuid.UUID,
    actor: Actor = Depends(get_current_actor),
):
    await MessageService.delete_message(actor, message_id)


@router.get("/chat/{chat_id}", response_model=MessagesResponse)
async def get_messages(
    chat_id: uuid.UUID,
    before_id: uuid.UUID | None = None,
    limit: int = Query(50, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
):
    return await MessageService.get_messages(actor, chat_id, before_id, limit)


@router.get("/{message_id}/status", response_model=MessageStatusResponse)
async def get_message_status(
    message_id: uuid.UUID,
    actor: Actor = Depends(get_current_actor),
):
    return await MessageService.get_message_status(actor, message_id)


@router.post("/read", response_model=MarkReadResponse)
async def mark_chat_read(
    data: MarkReadIn,
    actor: Actor = Depends(get_current_actor),
):
    return await MessageService.mark_chat_read(
        actor, data.chat_id, data.up_to_message_id,
    )

from schemas.message import MessageEditIn

@router.patch("/{message_id}", response_model=MessageOut)
async def edit_message(
    message_id: uuid.UUID,
    data: MessageEditIn,
    actor: Actor = Depends(get_current_actor),
):
    return await MessageService.edit_message(actor, message_id, data.text)