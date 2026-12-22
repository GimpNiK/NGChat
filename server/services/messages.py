# services/messages.py
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, func, update
from sqlalchemy.orm import joinedload

from storage import get_db_orm
from storage.db_orm import (
    Chat, Message, MessageRecipient,
    ChatMember, RecipientStatus, MessageStatus, User, MessageAttachment
)
from sqlalchemy.orm import joinedload, selectinload
from schemas.actor import Actor
from schemas.message import (
    MessageOut, MessageAttachmentOut,
    MessagesResponse, RecipientStatusOut,
    MessageStatusResponse, MarkReadResponse,
)
from services.errors import NotFoundError, ForbiddenError, ValidationError
from services.events import EventPublisher

from config import settings


class MessageServiceTp:
    # ---------- внутреннее ----------

    async def _assert_member(self, s, chat_id: uuid.UUID, user_id: uuid.UUID):
        member = await s.scalar(
            select(ChatMember).where(
                ChatMember.chat_id == chat_id,
                ChatMember.user_id == user_id,
                ChatMember.left_at.is_(None),
            )
        )
        if not member:
            raise ForbiddenError("not a chat member")
        return member

    async def _recipients(
        self, s, chat_id: uuid.UUID, exclude_user_id: uuid.UUID,
    ) -> list[uuid.UUID]:
        rows = (await s.scalars(
            select(ChatMember.user_id).where(
                ChatMember.chat_id == chat_id,
                ChatMember.left_at.is_(None),
                ChatMember.user_id != exclude_user_id,
            )
        )).all()
        return list(rows)

    async def _next_seq(self, s, chat_id: uuid.UUID) -> int:
        """
        Атомарно инкрементит Chat.last_seq через UPDATE ... RETURNING.
        При параллельных отправках каждая транзакция получит своё значение.
        """
        seq = await s.scalar(
            update(Chat)
            .where(Chat.id == chat_id)
            .values(last_seq=Chat.last_seq + 1)
            .returning(Chat.last_seq)
        )
        if seq is None:
            raise NotFoundError("chat not found")
        return seq

    async def _to_message_out(self, s, msg: Message) -> MessageOut:
        author = await s.get(User, msg.author_id)
        attachments = (await s.scalars(
            select(MessageAttachment).where(MessageAttachment.message_id == msg.id)
        )).all()
        recipients = (await s.scalars(
            select(MessageRecipient).where(MessageRecipient.message_id == msg.id)
        )).all()

        return MessageOut(
            id=msg.id,
            chat_id=msg.chat_id,
            author_id=msg.author_id,
            author_role=author.role.value if author else "SYSTEM",
            reply_to_id=msg.reply_to_id,
            seq=msg.seq,
            text=msg.text,
            status=msg.status.value,
            is_deleted=msg.is_deleted,
            created_at=msg.created_at,
            edited_at=msg.edited_at,
            deleted_at=msg.deleted_at,
            attachments=[MessageAttachmentOut.model_validate(a) for a in attachments],
            recipients=[
                RecipientStatusOut(user_id=r.user_id, status=r.status.value)
                for r in recipients
            ],
        )

    # ---------- отправка ----------

    async def send_message(
        self, actor: Actor, chat_id: uuid.UUID, text: str,
        idempotency_key: str | None = None,
    ) -> MessageOut:
        async with get_db_orm() as s:
            await self._assert_member(s, chat_id, actor.user_id)
            if not text or not text.strip():
                raise ValidationError("empty message")

            seq = await self._next_seq(s, chat_id)
            msg = Message(
                chat_id=chat_id,
                author_id=actor.user_id,
                text=text,
                status=MessageStatus.SENT,
                seq=seq,
            )
            s.add(msg)
            await s.flush()

            recipients = await self._recipients(s, chat_id, actor.user_id)
            for uid in recipients:
                s.add(MessageRecipient(
                    message_id=msg.id,
                    user_id=uid,
                    status=RecipientStatus.PENDING,
                ))

            await s.flush()
            await EventPublisher.new_message(
                chat_id=chat_id,
                message_id=msg.id,
                author_id=actor.user_id,
                text=text,
                created_at=msg.created_at,
                author_role=actor.role.value,
                reply_to_id=msg.reply_to_id,
                recipients=recipients,
                seq=msg.seq,
            )
            return await self._to_message_out(s, msg)

    async def reply_message(
        self, actor: Actor, chat_id: uuid.UUID,
        reply_to_id: uuid.UUID, text: str,
    ) -> MessageOut:
        async with get_db_orm() as s:
            await self._assert_member(s, chat_id, actor.user_id)
            parent = await s.get(Message, reply_to_id)
            if not parent or parent.chat_id != chat_id or parent.is_deleted:
                raise ValidationError("invalid reply target")

            seq = await self._next_seq(s, chat_id)
            msg = Message(
                chat_id=chat_id,
                author_id=actor.user_id,
                reply_to_id=reply_to_id,
                text=text,
                status=MessageStatus.SENT,
                seq=seq,
            )
            s.add(msg)
            await s.flush()

            recipients = await self._recipients(s, chat_id, actor.user_id)
            for uid in recipients:
                s.add(MessageRecipient(
                    message_id=msg.id,
                    user_id=uid,
                    status=RecipientStatus.PENDING,
                ))

            await s.flush()
            await EventPublisher.new_message(
                chat_id=chat_id,
                message_id=msg.id,
                author_id=actor.user_id,
                text=text,
                created_at=msg.created_at,
                author_role=actor.role.value,
                reply_to_id=msg.reply_to_id,
                recipients=recipients,
                seq=msg.seq,
            )
            return await self._to_message_out(s, msg)

    # ---------- удаление ----------

    async def delete_message(self, actor: Actor, message_id: uuid.UUID) -> None:
        async with get_db_orm() as s:
            msg = await s.get(Message, message_id)
            if not msg or msg.is_deleted:
                raise NotFoundError("message not found")

            if actor.role.value != "SYSTEM":
                if msg.author_id != actor.user_id:
                    raise ForbiddenError("only author can delete")
                now = datetime.now(timezone.utc)
                created = msg.created_at
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                if now - created > settings.MESSAGE_DELETE_WINDOW:
                    raise ForbiddenError("delete window expired")

            msg.is_deleted = True
            msg.deleted_at = datetime.now(timezone.utc)
            msg.status = MessageStatus.DELETED
            await s.flush()
            await EventPublisher.message_deleted(msg.chat_id, msg.id)

    # ---------- чтение ----------

    async def get_messages(self, actor, chat_id, before_id, limit):
        async with get_db_orm() as s:
            await self._assert_member(s, chat_id, actor.user_id)
            limit = min(max(limit, 1), 100)

            stmt = (
                select(Message)
                .where(Message.chat_id == chat_id, Message.is_deleted == False)
                .options(joinedload(Message.author))
                .options(selectinload(Message.attachments))
            )
            if before_id:
                anchor = await s.get(Message, before_id)
                if not anchor or anchor.chat_id != chat_id:
                    raise ValidationError("invalid anchor")
                stmt = stmt.where(Message.created_at < anchor.created_at)

            stmt = stmt.order_by(Message.created_at.desc()).limit(limit + 1)
            rows = (await s.scalars(stmt)).all()
            has_more = len(rows) > limit
            msgs = list(reversed(rows[:limit]))

            # Батч recipients
            msg_ids = [m.id for m in msgs]
            rec_map: dict[uuid.UUID, list[RecipientStatusOut]] = {}
            if msg_ids:
                rec_rows = (await s.scalars(
                    select(MessageRecipient).where(MessageRecipient.message_id.in_(msg_ids))
                )).all()
                for r in rec_rows:
                    rec_map.setdefault(r.message_id, []).append(
                        RecipientStatusOut(user_id=r.user_id, status=r.status.value)
                    )

            items = [
                MessageOut(
                    id=m.id,
                    chat_id=m.chat_id,
                    author_id=m.author_id,
                    author_role=m.author.role.value if m.author else "SYSTEM",
                    reply_to_id=m.reply_to_id,
                    seq=m.seq,
                    text=m.text,
                    status=m.status.value,
                    is_deleted=m.is_deleted,
                    created_at=m.created_at,
                    edited_at=m.edited_at,
                    deleted_at=m.deleted_at,
                    attachments=[MessageAttachmentOut.model_validate(a) for a in m.attachments],
                    recipients=rec_map.get(m.id, []),
                )
                for m in msgs
            ]
            return MessagesResponse(items=items, has_more=has_more)

    async def get_message_status(
        self, actor: Actor, message_id: uuid.UUID,
    ) -> MessageStatusResponse:
        async with get_db_orm() as s:
            msg = await s.get(Message, message_id)
            if not msg:
                raise NotFoundError("message not found")

            rows = (await s.scalars(
                select(MessageRecipient).where(
                    MessageRecipient.message_id == message_id
                )
            )).all()

            return MessageStatusResponse(
                message_id=message_id,
                status=msg.status.value,
                recipients=[
                    RecipientStatusOut(
                        user_id=r.user_id,
                        status=r.status.value,
                    )
                    for r in rows
                ],
            )

    async def mark_chat_read(
        self, actor: Actor, chat_id: uuid.UUID,
        up_to_message_id: uuid.UUID | None,
    ) -> MarkReadResponse:
        async with get_db_orm() as s:
            await self._assert_member(s, chat_id, actor.user_id)

            stmt = (
                select(MessageRecipient)
                .join(Message)
                .where(
                    Message.chat_id == chat_id,
                    MessageRecipient.user_id == actor.user_id,
                    MessageRecipient.status != RecipientStatus.READ,
                )
            )
            if up_to_message_id:
                anchor = await s.get(Message, up_to_message_id)
                if not anchor or anchor.chat_id != chat_id:
                    raise ValidationError("invalid anchor")
                stmt = stmt.where(Message.created_at <= anchor.created_at)

            rows = (await s.scalars(stmt)).all()
            now = datetime.now(timezone.utc)

            for r in rows:
                r.status = RecipientStatus.READ
                r.updated_at = now
                await EventPublisher.message_read(
                    chat_id, r.message_id, actor.user_id,
                )

            await s.flush()
            return MarkReadResponse(marked=len(rows))
    async def edit_message(
        self, actor: Actor, message_id: uuid.UUID, text: str,
    ) -> MessageOut:
        async with get_db_orm() as s:
            msg = await s.get(Message, message_id)
            if not msg or msg.is_deleted:
                raise NotFoundError("message not found")
            if actor.role.value != "SYSTEM" and msg.author_id != actor.user_id:
                raise ForbiddenError("only author can edit")
            if not text or not text.strip():
                raise ValidationError("empty message")

            msg.text = text
            msg.edited_at = datetime.now(timezone.utc)
            await s.flush()
            await EventPublisher.message_edited(
                msg.chat_id, msg.id, text=text, edited_at=msg.edited_at,
            )
            return await self._to_message_out(s, msg)

MessageService = MessageServiceTp()