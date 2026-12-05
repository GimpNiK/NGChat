import uuid
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, func
from models import Message, MessageRecipient, ChatMember, RecipientStatus, MessageStatus
from schemas.actor import Actor
from services.errors import NotFoundError, ForbiddenError, ValidationError
from services.events import EventPublisher

class MessageServiceTp:
    events = EventPublisher
    DELETE_WINDOW = timedelta(days=3)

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

    async def _recipients(self, s, chat_id: uuid.UUID, exclude_user_id: uuid.UUID) -> list[uuid.UUID]:
        rows = (await s.scalars(
            select(ChatMember.user_id).where(
                ChatMember.chat_id == chat_id,
                ChatMember.left_at.is_(None),
                ChatMember.user_id != exclude_user_id,
            )
        )).all()
        return list(rows)

    async def send_message(self, actor: Actor, chat_id: uuid.UUID, text: str, idempotency_key: str | None = None) -> Message:
        from models import get_db
        async with get_db() as s:
            await self._assert_member(s, chat_id, actor.user_id)
            if not text or not text.strip():
                raise ValidationError("empty message")

            msg = Message(chat_id=chat_id, author_id=actor.user_id, text=text, status=MessageStatus.SENT)
            s.add(msg)
            await s.flush()

            recipients = await self._recipients(s, chat_id, actor.user_id)
            for uid in recipients:
                s.add(MessageRecipient(message_id=msg.id, user_id=uid, status=RecipientStatus.PENDING))
            
            await s.flush()
            self.events.new_message(chat_id, msg.id, actor.user_id, text[:80], msg.created_at.isoformat(), unread=len(recipients))
            return msg

    async def reply_message(self, actor: Actor, chat_id: uuid.UUID, reply_to_id: uuid.UUID, text: str) -> Message:
        from models import get_db
        async with get_db() as s:
            await self._assert_member(s, chat_id, actor.user_id)
            parent = await s.get(Message, reply_to_id)
            if not parent or parent.chat_id != chat_id or parent.is_deleted:
                raise ValidationError("invalid reply target")

            msg = Message(chat_id=chat_id, author_id=actor.user_id, reply_to_id=reply_to_id, text=text, status=MessageStatus.SENT)
            s.add(msg)
            await s.flush()

            recipients = await self._recipients(s, chat_id, actor.user_id)
            for uid in recipients:
                s.add(MessageRecipient(message_id=msg.id, user_id=uid, status=RecipientStatus.PENDING))
            
            await s.flush()
            self.events.new_message(chat_id, msg.id, actor.user_id, text[:80], msg.created_at.isoformat(), unread=len(recipients))
            return msg

    async def delete_message(self, actor: Actor, message_id: uuid.UUID) -> None:
        from models import get_db
        async with get_db() as s:
            msg = await s.get(Message, message_id)
            if not msg or msg.is_deleted:
                raise NotFoundError("message not found")
            
            if actor.role.value != "SYSTEM":
                if msg.author_id != actor.user_id:
                    raise ForbiddenError("only author can delete")
                if datetime.now(timezone.utc) - msg.created_at > self.DELETE_WINDOW:
                    raise ForbiddenError("delete window expired")

            msg.is_deleted = True
            msg.deleted_at = datetime.now(timezone.utc)
            msg.status = MessageStatus.DELETED
            await s.flush()
            self.events.message_deleted(msg.chat_id, msg.id, actor.user_id)

    async def get_messages(self, actor: Actor, chat_id: uuid.UUID, before_id: str | None, limit: int) -> tuple[list[dict], bool]:
        from models import get_db
        from sqlalchemy.orm import joinedload
        
        async with get_db() as s:
            await self._assert_member(s, chat_id, actor.user_id)
            limit = min(max(limit, 1), 100)
            
            stmt = select(Message).where(Message.chat_id == chat_id, Message.is_deleted == False)
            
            # 👇 Явно загружаем автора (User), чтобы избежать MissingGreenlet
            stmt = stmt.options(joinedload(Message.author))
            
            if before_id:
                anchor = await s.get(Message, uuid.UUID(str(before_id)))
                if not anchor or anchor.chat_id != chat_id:
                    raise ValidationError("invalid anchor")
                stmt = stmt.where(Message.created_at < anchor.created_at)
            
            stmt = stmt.order_by(Message.created_at.desc()).limit(limit + 1)
            rows = (await s.scalars(stmt)).all()
            
            has_more = len(rows) > limit
            msgs = list(reversed(rows[:limit]))
            
            return [{
                "id": str(m.id),
                "author_id": str(m.author_id),
                "author_role": m.author.role.value if m.author else "SYSTEM", # Теперь работает безопасно
                "reply_to_id": str(m.reply_to_id) if m.reply_to_id else None,
                "text": m.text,
                "status": m.status.value,
                "created_at": m.created_at.isoformat(),
            } for m in msgs], has_more

    async def get_message_status(self,actor:Actor, message_id: uuid.UUID) -> dict:
        from models import get_db
        async with get_db() as s:
            msg = await s.get(Message, message_id)
            if not msg:
                raise NotFoundError("message not found")
            
            rows = (await s.scalars(
                select(MessageRecipient).where(MessageRecipient.message_id == message_id)
            )).all()
            
            return {
                "message_id": str(message_id),
                "status": msg.status.value,
                "recipients": [{"user_id": str(r.user_id), "status": r.status.value} for r in rows],
            }

    async def mark_chat_read(self, actor: Actor, chat_id: uuid.UUID, up_to_message_id: str | None) -> int:
        from models import get_db
        async with get_db() as s:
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
                anchor = await s.get(Message, uuid.UUID(str(up_to_message_id)))
                if not anchor or anchor.chat_id != chat_id:
                    raise ValidationError("invalid anchor")
                stmt = stmt.where(Message.created_at <= anchor.created_at)
            
            rows = (await s.scalars(stmt)).all()
            now = datetime.now(timezone.utc)
            
            for r in rows:
                r.status = RecipientStatus.READ
                r.updated_at = now
                self.events.message_read(chat_id, r.message_id, actor.user_id, now.isoformat())
            
            await s.flush()
            return len(rows)

MessageService = MessageServiceTp()