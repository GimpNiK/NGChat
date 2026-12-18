# services/chats.py
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, func

from storage import (
    Chat, ChatMember, ChatType, ChatMemberRole,
    UserRole, User, Message, MessageRecipient, RecipientStatus,
    get_db_orm,
)
from schemas.actor import Actor
from schemas.chat import (
    ChatCard, LastMessageShort,
    ChatsListResponse, ChatMemberOut, ChatMembersResponse,
)
from services.errors import (
    NotFoundError, ForbiddenError, ValidationError, ConflictError,
)
from services.events import EventPublisher


class ChatServiceTp:
    # ---------- внутреннее ----------

    async def _assert_member(
        self, s, chat_id: uuid.UUID, user_id: uuid.UUID,
    ) -> ChatMember:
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

    async def _assert_can_manage(
        self, s, chat_id: uuid.UUID, actor: Actor,
    ) -> ChatMember:
        """
        Управлять чатом (менять title, добавлять/удалять участников,
        удалять чат) может OWNER/ADMIN чата или SYSTEM.
        """
        if actor.role == UserRole.SYSTEM:
            return None  # type: ignore[return-value]
        member = await self._assert_member(s, chat_id, actor.user_id)
        if member.role not in (ChatMemberRole.OWNER, ChatMemberRole.ADMIN):
            raise ForbiddenError("only owner/admin can manage chat")
        return member

    # ---------- создание ----------

    async def create_chat(
        self,
        actor: Actor,
        chat_type: str,
        title: str | None,
        group_name: str | None,
        member_ids: list[uuid.UUID],
    ) -> ChatCard:
        async with get_db_orm() as s:
            c_type = ChatType(chat_type)
            uids = list(member_ids)
            final_title = title or group_name

            if c_type == ChatType.DM:
                final_title = None
                if len(set(uids)) != 1:
                    raise ValidationError("DM requires exactly 1 other member")

                other_uid = uids[0]

                chats_a = select(ChatMember.chat_id).where(
                    ChatMember.user_id == actor.user_id,
                    ChatMember.left_at.is_(None),
                )
                chats_b = select(ChatMember.chat_id).where(
                    ChatMember.user_id == other_uid,
                    ChatMember.left_at.is_(None),
                )

                existing_dm_id = await s.scalar(
                    select(Chat.id).where(
                        Chat.type == ChatType.DM,
                        Chat.id.in_(chats_a.intersect(chats_b)),
                    ).limit(1)
                )

                if existing_dm_id:
                    existing_chat = await s.get(Chat, existing_dm_id)
                    if existing_chat is None:
                        raise NotFoundError("Chat not found")
                    return await self._chat_card(s, existing_chat, actor)

            elif c_type in (ChatType.CLASS, ChatType.CUSTOM):
                if not final_title:
                    raise ValidationError("title or group_name required for CLASS/CUSTOM")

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

            all_members = set(uids) | {actor.user_id}
            for uid in all_members:
                role = ChatMemberRole.OWNER if uid == actor.user_id else ChatMemberRole.MEMBER
                s.add(ChatMember(chat_id=chat.id, user_id=uid, role=role))

            await s.flush()
            await EventPublisher.chat_created(chat.id, members=list(all_members))
            return await self._chat_card(s, chat, actor)

    # ---------- обновление ----------

    async def update_chat(
        self, actor: Actor, chat_id: uuid.UUID, data: dict,
    ) -> ChatCard:
        async with get_db_orm() as s:
            chat = await s.get(Chat, chat_id)
            if not chat:
                raise NotFoundError("chat not found")
            await self._assert_can_manage(s, chat_id, actor)

            for key in ("title", "group_name"):
                if key in data:
                    setattr(chat, key, data[key])

            chat.updated_at = datetime.now(timezone.utc)
            await s.flush()
            await EventPublisher.chat_updated(chat.id)
            return await self._chat_card(s, chat, actor)

    # ---------- чтение ----------

    async def get_chats(
        self, actor: Actor, page: int, limit: int,
    ) -> ChatsListResponse:
        async with get_db_orm() as s:
            limit = min(max(limit, 1), 100)
            stmt = (
                select(Chat)
                .join(ChatMember, ChatMember.chat_id == Chat.id)
                .where(
                    ChatMember.user_id == actor.user_id,
                    ChatMember.left_at.is_(None),
                )
                .order_by(Chat.updated_at.desc())
            )
            total = await s.scalar(select(func.count()).select_from(stmt.subquery()))
            chats = (await s.scalars(
                stmt.offset((page - 1) * limit).limit(limit)
            )).all()

            items = [await self._chat_card(s, c, actor) for c in chats]
            return ChatsListResponse(
                items=items, total=total or 0, page=page, limit=limit,
            )

    async def _chat_card(self, s, chat: Chat, actor: Actor) -> ChatCard:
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

        display_title = chat.title
        if chat.type == ChatType.DM:
            other_user_name = await s.scalar(
                select(User.full_name)
                .join(ChatMember, ChatMember.user_id == User.id)
                .where(
                    ChatMember.chat_id == chat.id,
                    ChatMember.user_id != actor.user_id,
                    ChatMember.left_at.is_(None),
                )
                .limit(1)
            )
            display_title = other_user_name or "Неизвестный пользователь"

        return ChatCard(
            id=chat.id,
            type=chat.type.value,
            title=display_title,
            last_message=None if not last_msg else LastMessageShort(
                id=last_msg.id,
                text=last_msg.text,
                created_at=last_msg.created_at,
            ),
            unread=unread or 0,
        )

    async def get_chat_by_id(
        self, actor: Actor, chat_id: uuid.UUID,
    ) -> ChatCard:
        async with get_db_orm() as s:
            chat = await s.get(Chat, chat_id)
            if not chat:
                raise NotFoundError("chat not found")
            if actor.role != UserRole.SYSTEM:
                await self._assert_member(s, chat_id, actor.user_id)
            return await self._chat_card(s, chat, actor)

    async def get_chat_members(
        self, actor: Actor, chat_id: uuid.UUID,
    ) -> ChatMembersResponse:
        async with get_db_orm() as s:
            await self._assert_member(s, chat_id, actor.user_id)
            rows = (await s.scalars(
                select(ChatMember).where(
                    ChatMember.chat_id == chat_id,
                    ChatMember.left_at.is_(None),
                )
            )).all()
            return ChatMembersResponse(items=[
                ChatMemberOut(
                    user_id=m.user_id,
                    role=m.role.value,
                    joined_at=m.joined_at,
                )
                for m in rows
            ])

    # ---------- состав ----------

    async def add_chat_member(
        self, actor: Actor, chat_id: uuid.UUID, user_id: uuid.UUID,
        role: str = "MEMBER",
    ) -> ChatMemberOut:
        async with get_db_orm() as s:
            chat = await s.get(Chat, chat_id)
            if not chat:
                raise NotFoundError("chat not found")
            await self._assert_can_manage(s, chat_id, actor)

            user = await s.get(User, user_id)
            if not user or not user.is_active:
                raise NotFoundError("user not found")

            existing = await s.scalar(
                select(ChatMember).where(
                    ChatMember.chat_id == chat_id,
                    ChatMember.user_id == user_id,
                )
            )
            if existing:
                existing.left_at = None
                existing.role = ChatMemberRole(role)
                await s.flush()
                await EventPublisher.chat_members_changed(chat_id)
                return ChatMemberOut(
                    user_id=existing.user_id,
                    role=existing.role.value,
                    joined_at=existing.joined_at,
                )

            member = ChatMember(
                chat_id=chat_id, user_id=user_id, role=ChatMemberRole(role),
            )
            s.add(member)
            await s.flush()
            await EventPublisher.chat_members_changed(chat_id)
            return ChatMemberOut(
                user_id=member.user_id,
                role=member.role.value,
                joined_at=member.joined_at,
            )

    async def leave_chat(self, actor: Actor, chat_id: uuid.UUID) -> None:
        async with get_db_orm() as s:
            member = await self._assert_member(s, chat_id, actor.user_id)
            member.left_at = datetime.now(timezone.utc)
            await s.flush()
            await EventPublisher.chat_members_changed(chat_id)

    async def remove_chat_member(
        self, actor: Actor, chat_id: uuid.UUID, user_id: uuid.UUID,
    ) -> None:
        async with get_db_orm() as s:
            await self._assert_can_manage(s, chat_id, actor)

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
            await EventPublisher.chat_members_changed(chat_id)

    async def delete_chat(self, actor: Actor, chat_id: uuid.UUID) -> None:
        async with get_db_orm() as s:
            chat = await s.get(Chat, chat_id)
            if not chat:
                raise NotFoundError("chat not found")
            await self._assert_can_manage(s, chat_id, actor)

            # chat_deleted сам запрашивает участников — вызываем ДО удаления
            await EventPublisher.chat_deleted(chat_id)
            await s.delete(chat)
            await s.flush()


ChatService = ChatServiceTp()