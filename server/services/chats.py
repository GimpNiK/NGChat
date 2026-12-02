import uuid
from datetime import datetime, timezone
from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session

from models import Chat, ChatMember, ChatType, ChatMemberRole, UserRole, User
from errors import NotFoundError, ForbiddenError, ValidationError, ConflictError
from auth_context import Actor
from events import EventPublisher

class ChatService:
    def __init__(self, session: Session, events: EventPublisher):
        self.s = session
        self.events = events

    def _get_chat(self, chat_id: uuid.UUID) -> Chat:
        chat = self.s.get(Chat, chat_id)
        if not chat:
            raise NotFoundError("chat not found")
        return chat

    def assert_member(self, chat_id: uuid.UUID, user_id: uuid.UUID) -> ChatMember:
        member = self.s.scalar(
            select(ChatMember).where(
                ChatMember.chat_id == chat_id,
                ChatMember.user_id == user_id,
                ChatMember.left_at.is_(None),
            )
        )
        if not member:
            raise ForbiddenError("not a chat member")
        return member

    def create_chat(self, actor: Actor, chat_type: ChatType, title: str | None,
                    group_name: str | None, member_ids: list[uuid.UUID]) -> Chat:
        if actor.role not in (UserRole.TEACHER, UserRole.SUPER_TEACHER):
            raise ForbiddenError("teacher or dean only")
        if chat_type == ChatType.DM:
            if len(set(member_ids)) != 2:
                raise ValidationError("DM must have exactly two members")
            a, b = sorted(member_ids)
            existing = self.s.scalar(
                select(Chat)
                .join(ChatMember)
                .where(Chat.type == ChatType.DM)
                .group_by(Chat.id)
                .having(func.count(ChatMember.id) == 2)
            )
            # полноценная проверка пары — через подзапрос; здесь упрощённо
        if chat_type == ChatType.CLASS and not group_name:
            raise ValidationError("group_name required for CLASS")

        chat = Chat(
            type=chat_type,
            title=title,
            group_name=group_name,
            created_by_id=actor.user_id,
        )
        self.s.add(chat)
        self.s.flush()

        for uid in set(member_ids) | {actor.user_id}:
            self.s.add(ChatMember(chat_id=chat.id, user_id=uid, role=ChatMemberRole.MEMBER))
        self.s.commit()
        self.events.chat_updated(chat.id, "created")
        return chat

    def update_chat(self, actor: Actor, chat_id: uuid.UUID, data: dict) -> Chat:
        if actor.role not in (UserRole.TEACHER, UserRole.SUPER_TEACHER):
            raise ForbiddenError("teacher or dean only")
        chat = self._get_chat(chat_id)
        self.assert_member(chat_id, actor.user_id)
        for key in ("title", "group_name"):
            if key in data:
                setattr(chat, key, data[key])
        chat.updated_at = datetime.now(timezone.utc)
        self.s.commit()
        self.events.chat_updated(chat.id, "updated")
        return chat

    def get_chats(self, actor: Actor, page: int, limit: int):
        limit = min(max(limit, 1), 100)
        stmt = (
            select(Chat)
            .join(ChatMember, ChatMember.chat_id == Chat.id)
            .where(ChatMember.user_id == actor.user_id, ChatMember.left_at.is_(None))
            .order_by(Chat.updated_at.desc())
        )
        total = self.s.scalar(select(func.count()).select_from(stmt.subquery()))
        chats = self.s.scalars(stmt.offset((page - 1) * limit).limit(limit)).all()
        return [self._chat_card(c, actor) for c in chats], total

    def _chat_card(self, chat: Chat, actor: Actor) -> dict:
        last_msg = self.s.scalar(
            select(__import__("models").Message)
            .where(__import__("models").Message.chat_id == chat.id, __import__("models").Message.is_deleted == False)
            .order_by(__import__("models").Message.created_at.desc())
            .limit(1)
        )
        unread = self.s.scalar(
            select(func.count(__import__("models").MessageRecipient.id))
            .join(__import__("models").Message)
            .where(
                __import__("models").Message.chat_id == chat.id,
                __import__("models").MessageRecipient.user_id == actor.user_id,
                __import__("models").MessageRecipient.status != __import__("models").RecipientStatus.READ,
            )
        )
        return {
            "id": str(chat.id),
            "type": chat.type.value,
            "title": chat.title,
            "group_name": chat.group_name,
            "last_message": None if not last_msg else {
                "id": str(last_msg.id), "text": last_msg.text, "created_at": last_msg.created_at,
            },
            "unread": unread or 0,
        }

    def get_chat_by_id(self, actor: Actor, chat_id: uuid.UUID) -> dict:
        chat = self._get_chat(chat_id)
        if actor.role != UserRole.SYSTEM:
            self.assert_member(chat_id, actor.user_id)
        return self._chat_card(chat, actor)

    def get_chat_members(self, actor: Actor, chat_id: uuid.UUID):
        self.assert_member(chat_id, actor.user_id)
        rows = self.s.scalars(
            select(ChatMember).where(ChatMember.chat_id == chat_id, ChatMember.left_at.is_(None))
        ).all()
        return [{"user_id": str(m.user_id), "role": m.role.value, "joined_at": m.joined_at} for m in rows]

    def add_chat_member(self, actor: Actor, chat_id: uuid.UUID, user_id: uuid.UUID,
                        role: ChatMemberRole = ChatMemberRole.MEMBER) -> ChatMember:
        if actor.role not in (UserRole.TEACHER, UserRole.SUPER_TEACHER):
            raise ForbiddenError("teacher or dean only")
        self._get_chat(chat_id)
        user = self.s.get(User, user_id)
        if not user or not user.is_active:
            raise NotFoundError("user not found")

        existing = self.s.scalar(
            select(ChatMember).where(ChatMember.chat_id == chat_id, ChatMember.user_id == user_id)
        )
        if existing:
            existing.left_at = None
            existing.role = role
            self.s.commit()
            self.events.chat_members_changed(chat_id, user_id, "added")
            return existing

        member = ChatMember(chat_id=chat_id, user_id=user_id, role=role)
        self.s.add(member)
        self.s.commit()
        self.events.chat_members_changed(chat_id, user_id, "added")
        return member

    def leave_chat(self, actor: Actor, chat_id: uuid.UUID) -> None:
        member = self.assert_member(chat_id, actor.user_id)
        member.left_at = datetime.now(timezone.utc)
        self.s.commit()
        self.events.chat_members_changed(chat_id, actor.user_id, "left")

    def remove_chat_member(self, actor: Actor, chat_id: uuid.UUID, user_id: uuid.UUID) -> None:
        if actor.role not in (UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.SYSTEM):
            raise ForbiddenError("teacher, dean or system only")
        member = self.s.scalar(
            select(ChatMember).where(
                ChatMember.chat_id == chat_id,
                ChatMember.user_id == user_id,
                ChatMember.left_at.is_(None),
            )
        )
        if not member:
            raise NotFoundError("member not found")
        member.left_at = datetime.now(timezone.utc)
        self.s.commit()
        self.events.chat_members_changed(chat_id, user_id, "removed")

    def delete_chat(self, actor: Actor, chat_id: uuid.UUID) -> None:
        if actor.role not in (UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.SYSTEM):
            raise ForbiddenError("teacher, dean or system only")
        chat = self._get_chat(chat_id)
        self.s.delete(chat)
        self.s.commit()
        self.events.chat_deleted(chat_id)