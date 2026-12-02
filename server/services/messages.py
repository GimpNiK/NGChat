import uuid
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from models import Message, MessageRecipient, ChatMember, RecipientStatus, MessageStatus, UserRole
from errors import NotFoundError, ForbiddenError, ValidationError
from auth_context import Actor
from events import EventPublisher
from chats import ChatService

class MessageService:
    DELETE_WINDOW = timedelta(days=3)

    def __init__(self, session: Session, chats: ChatService, events: EventPublisher):
        self.s = session
        self.chats = chats
        self.events = events

    def _recipients(self, chat_id: uuid.UUID, exclude_user_id: uuid.UUID) -> list[uuid.UUID]:
        rows = self.s.scalars(
            select(ChatMember.user_id).where(
                ChatMember.chat_id == chat_id,
                ChatMember.left_at.is_(None),
                ChatMember.user_id != exclude_user_id,
            )
        ).all()
        return list(rows)

    def send_message(self, actor: Actor, chat_id: uuid.UUID, text: str,
                     idempotency_key: str | None = None) -> Message:
        self.chats.assert_member(chat_id, actor.user_id)
        if not text or not text.strip():
            raise ValidationError("empty message")
        if idempotency_key:
            existing = self.s.scalar(
                select(Message).where(Message.chat_id == chat_id, Message.text == text)
            )
            # в реальности — отдельное поле idempotency_key с уникальным индексом
        msg = Message(chat_id=chat_id, author_id=actor.user_id, text=text, status=MessageStatus.SENT)
        self.s.add(msg)
        self.s.flush()
        for uid in self._recipients(chat_id, actor.user_id):
            self.s.add(MessageRecipient(message_id=msg.id, user_id=uid, status=RecipientStatus.PENDING))
        self.s.commit()
        self.events.new_message(chat_id, msg.id, actor.user_id, text[:80], msg.created_at,
                                unread=len(self._recipients(chat_id, actor.user_id)))
        return msg

    def reply_message(self, actor: Actor, chat_id: uuid.UUID, reply_to_id: uuid.UUID, text: str) -> Message:
        self.chats.assert_member(chat_id, actor.user_id)
        parent = self.s.get(Message, reply_to_id)
        if not parent or parent.chat_id != chat_id or parent.is_deleted:
            raise ValidationError("invalid reply target")
        msg = Message(chat_id=chat_id, author_id=actor.user_id, reply_to_id=reply_to_id,
                      text=text, status=MessageStatus.SENT)
        self.s.add(msg)
        self.s.flush()
        for uid in self._recipients(chat_id, actor.user_id):
            self.s.add(MessageRecipient(message_id=msg.id, user_id=uid, status=RecipientStatus.PENDING))
        self.s.commit()
        self.events.new_message(chat_id, msg.id, actor.user_id, text[:80], msg.created_at,
                                unread=len(self._recipients(chat_id, actor.user_id)))
        return msg

    def delete_message(self, actor: Actor, message_id: uuid.UUID) -> None:
        msg = self.s.get(Message, message_id)
        if not msg or msg.is_deleted:
            raise NotFoundError("message not found")
        if actor.role != UserRole.SYSTEM:
            if msg.author_id != actor.user_id:
                raise ForbiddenError("only author can delete")
            if datetime.now(timezone.utc) - msg.created_at > self.DELETE_WINDOW:
                raise ForbiddenError("delete window expired")
        msg.is_deleted = True
        msg.deleted_at = datetime.now(timezone.utc)
        msg.status = MessageStatus.DELETED
        self.s.commit()
        self.events.message_deleted(msg.chat_id, msg.id, actor.user_id)

    def get_messages(self, actor: Actor, chat_id: uuid.UUID, before_id: uuid.UUID | None, limit: int):
        self.chats.assert_member(chat_id, actor.user_id)
        limit = min(max(limit, 1), 100)
        stmt = select(Message).where(Message.chat_id == chat_id, Message.is_deleted == False)
        if before_id:
            anchor = self.s.get(Message, before_id)
            if not anchor or anchor.chat_id != chat_id:
                raise ValidationError("invalid anchor")
            stmt = stmt.where(Message.created_at < anchor.created_at)
        stmt = stmt.order_by(Message.created_at.desc()).limit(limit + 1)
        rows = self.s.scalars(stmt).all()
        has_more = len(rows) > limit
        return list(reversed(rows[:limit])), has_more

    def get_message_status(self, actor: Actor, message_id: uuid.UUID) -> dict:
        msg = self.s.get(Message, message_id)
        if not msg:
            raise NotFoundError("message not found")
        self.chats.assert_member(msg.chat_id, actor.user_id)
        rows = self.s.scalars(
            select(MessageRecipient).where(MessageRecipient.message_id == message_id)
        ).all()
        return {
            "message_id": str(message_id),
            "status": msg.status.value,
            "recipients": [{"user_id": str(r.user_id), "status": r.status.value} for r in rows],
        }

    def mark_chat_read(self, actor: Actor, chat_id: uuid.UUID, up_to_message_id: uuid.UUID | None) -> int:
        self.chats.assert_member(chat_id, actor.user_id)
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
            anchor = self.s.get(Message, up_to_message_id)
            if not anchor or anchor.chat_id != chat_id:
                raise ValidationError("invalid anchor")
            stmt = stmt.where(Message.created_at <= anchor.created_at)
        rows = self.s.scalars(stmt).all()
        now = datetime.now(timezone.utc)
        for r in rows:
            r.status = RecipientStatus.READ
            r.updated_at = now
            self.events.message_read(chat_id, r.message_id, actor.user_id, now)
        self.s.commit()
        return len(rows)