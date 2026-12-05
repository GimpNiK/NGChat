import uuid
from datetime import datetime, timezone
from sqlalchemy import select, func
from models import Chat, ChatMember, ChatType, ChatMemberRole, UserRole, User, Message, MessageRecipient, RecipientStatus
from schemas.actor import Actor
from services.errors import NotFoundError, ForbiddenError, ValidationError, ConflictError
from services.events import EventPublisher

class ChatServiceTp:
    events = EventPublisher

    async def _assert_member(self, s, chat_id: uuid.UUID, user_id: uuid.UUID) -> ChatMember:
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

    # Внутри класса ChatServiceTp, метод create_chat:
    async def create_chat(self, actor: Actor, chat_type: str, title: str | None, group_name: str | None, member_ids: list[str]) -> Chat:
        from models import get_db
        async with get_db() as s:
            c_type = ChatType(chat_type)
            uids = [uuid.UUID(str(uid)) for uid in member_ids]
            
            # В БД храним только title, group_name маппится в него
            final_title = title or group_name

            if c_type == ChatType.DM:
                final_title = None
                if len(set(uids)) != 1:
                    raise ValidationError("DM requires exactly 1 other member")
                
                other_uid = uids[0]
                
                # Ищем существующий ЛС через intersect (пересечение чатов обоих пользователей)
                chats_a = select(ChatMember.chat_id).where(
                    ChatMember.user_id == actor.user_id, 
                    ChatMember.left_at.is_(None)
                )
                chats_b = select(ChatMember.chat_id).where(
                    ChatMember.user_id == other_uid, 
                    ChatMember.left_at.is_(None)
                )
                
                existing_dm_id = await s.scalar(
                    select(Chat.id).where(
                        Chat.type == ChatType.DM,
                        Chat.id.in_(chats_a.intersect(chats_b))
                    ).limit(1)
                )
                
                if existing_dm_id:
                    existing_chat = await s.get(Chat, existing_dm_id)
                    # Явная проверка на None удовлетворяет строгий типизатор
                    if existing_chat is None:
                        raise NotFoundError("Chat not found")
                    return existing_chat

            elif c_type in (ChatType.CLASS, ChatType.CUSTOM):
                if not final_title:
                    raise ValidationError("title or group_name required for CLASS/CUSTOM")
                
                # Проверка уникальности имени чата
                exists = await s.scalar(
                    select(func.count()).select_from(Chat).where(
                        Chat.title == final_title
                    )
                )
                if exists and exists > 0:
                    raise ValidationError("Chat with this name already exists")

            chat = Chat(
                type=c_type,
                title=final_title,
                created_by_id=actor.user_id,
            )
            s.add(chat)
            await s.flush()
            
            for uid in set(uids) | {actor.user_id}:
                s.add(ChatMember(chat_id=chat.id, user_id=uid, role=ChatMemberRole.MEMBER))
            
            await s.flush()
            self.events.chat_updated(chat.id, "created")
            return chat
    

    async def update_chat(self, chat_id: uuid.UUID, data: dict) -> Chat:
        from models import get_db
        async with get_db() as s:
            chat = await s.get(Chat, chat_id)
            if not chat:
                raise NotFoundError("chat not found")
            
            for key in ("title", "group_name"):
                if key in data:
                    setattr(chat, key, data[key])
            
            chat.updated_at = datetime.now(timezone.utc)
            await s.flush()
            self.events.chat_updated(chat.id, "updated")
            return chat

    async def get_chats(self, actor: Actor, page: int, limit: int) -> tuple[list[dict], int]:
        from models import get_db
        async with get_db() as s:
            limit = min(max(limit, 1), 100)
            stmt = (
                select(Chat)
                .join(ChatMember, ChatMember.chat_id == Chat.id)
                .where(ChatMember.user_id == actor.user_id, ChatMember.left_at.is_(None))
                .order_by(Chat.updated_at.desc())
            )
            total = await s.scalar(select(func.count()).select_from(stmt.subquery()))
            chats = (await s.scalars(stmt.offset((page - 1) * limit).limit(limit))).all()
            
            return [await self._chat_card(s, c, actor) for c in chats], (total or 0)

    async def _chat_card(self, s, chat: Chat, actor: Actor) -> dict:
        last_msg = await s.scalar(
            select(Message)
            .where(Message.chat_id == chat.id, Message.is_deleted == False)
            .order_by(Message.created_at.desc())
            .limit(1)
        )
        unread = await s.scalar(
            select(func.count(MessageRecipient.id))
            .join(Message)
            .where(
                Message.chat_id == chat.id,
                MessageRecipient.user_id == actor.user_id,
                MessageRecipient.status != RecipientStatus.READ,
            )
        )
        
        # 👇 НОВАЯ ЛОГИКА: Если это ЛС, подставляем имя собеседника
        display_title = chat.title
        if chat.type == ChatType.DM:
            other_user_name = await s.scalar(
                select(User.full_name)
                .join(ChatMember, ChatMember.user_id == User.id)
                .where(
                    ChatMember.chat_id == chat.id,
                    ChatMember.user_id != actor.user_id,
                    ChatMember.left_at.is_(None)
                )
                .limit(1)
            )
            display_title = other_user_name or "Неизвестный пользователь"

        return {
            "id": str(chat.id),
            "type": chat.type.value,
            "title": display_title,  # 👈 Возвращаем вычисленное имя
            "last_message": None if not last_msg else {
                "id": str(last_msg.id), "text": last_msg.text, "created_at": last_msg.created_at.isoformat(),
            },
            "unread": unread or 0,
        }

    async def get_chat_by_id(self, actor: Actor, chat_id: uuid.UUID) -> dict:
        from models import get_db
        async with get_db() as s:
            chat = await s.get(Chat, chat_id)
            if not chat:
                raise NotFoundError("chat not found")
            if actor.role != UserRole.SYSTEM:
                await self._assert_member(s, chat_id, actor.user_id)
            
            # 👇 ИСПРАВЛЕНО: передаем реального actor, а не фиктивного SYSTEM
            return await self._chat_card(s, chat, actor)

    async def get_chat_members(self, chat_id: uuid.UUID) -> list[dict]:
        from models import get_db
        async with get_db() as s:
            rows = (await s.scalars(
                select(ChatMember).where(ChatMember.chat_id == chat_id, ChatMember.left_at.is_(None))
            )).all()
            return [{"user_id": str(m.user_id), "role": m.role.value, "joined_at": m.joined_at.isoformat()} for m in rows]

    async def add_chat_member(self, chat_id: uuid.UUID, user_id: uuid.UUID, role: str = "MEMBER") -> ChatMember:
        from models import get_db
        async with get_db() as s:
            chat = await s.get(Chat, chat_id)
            if not chat:
                raise NotFoundError("chat not found")
            
            user = await s.get(User, user_id)
            if not user or not user.is_active:
                raise NotFoundError("user not found")

            existing = await s.scalar(
                select(ChatMember).where(ChatMember.chat_id == chat_id, ChatMember.user_id == user_id)
            )
            if existing:
                existing.left_at = None
                existing.role = ChatMemberRole(role)
                await s.flush()
                self.events.chat_members_changed(chat_id, user_id, "added")
                return existing

            member = ChatMember(chat_id=chat_id, user_id=user_id, role=ChatMemberRole(role))
            s.add(member)
            await s.flush()
            self.events.chat_members_changed(chat_id, user_id, "added")
            return member

    async def leave_chat(self, actor: Actor, chat_id: uuid.UUID) -> None:
        from models import get_db
        async with get_db() as s:
            member = await self._assert_member(s, chat_id, actor.user_id)
            member.left_at = datetime.now(timezone.utc)
            await s.flush()
            self.events.chat_members_changed(chat_id, actor.user_id, "left")

    async def remove_chat_member(self, chat_id: uuid.UUID, user_id: uuid.UUID) -> None:
        from models import get_db
        async with get_db() as s:
            member = await s.scalar(
                select(ChatMember).where(
                    ChatMember.chat_id == chat_id,
                    ChatMember.user_id == user_id,
                    ChatMember.left_at.is_(None),
                )
            )
            if not member:
                raise NotFoundError("member not found")
            
            member.left_at = datetime.now(timezone.utc)
            await s.flush()
            self.events.chat_members_changed(chat_id, user_id, "removed")

    async def delete_chat(self, chat_id: uuid.UUID) -> None:
        from models import get_db
        async with get_db() as s:
            chat = await s.get(Chat, chat_id)
            if not chat:
                raise NotFoundError("chat not found")
            await s.delete(chat)
            await s.flush()
            self.events.chat_deleted(chat_id)

ChatService = ChatServiceTp()