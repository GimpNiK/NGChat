# services/broadcasts.py
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, func

from storage.db_orm import (
    Broadcast, BroadcastGroup, BroadcastGroupTarget, BroadcastRecipient,
    BroadcastStatus, BroadcastTargetType, RecipientStatus,
    UserRole, Chat, User, ChatMember,ChatType
)
from storage import get_db_orm
from schemas.actor import Actor
from schemas.broadcast import (
    BroadcastGroupOut, BroadcastGroupsResponse,
    BroadcastSentResponse, BroadcastGroupCreate,
)
from services.errors import (
    NotFoundError, ForbiddenError, ValidationError, ConflictError,
)
from services.events import EventPublisher


class BroadcastServiceTp:

    async def _require_sender(self, actor: Actor) -> None:
        if actor.role not in (
            UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.MODERATOR,
        ):
            raise ForbiddenError("teacher, dean or moderator only")

    # ---------- группы ----------

    async def create_broadcast_group(
        self, actor: Actor, data: BroadcastGroupCreate,
    ) -> BroadcastGroupOut:
        await self._require_sender(actor)
        if not data.title.strip():
            raise ValidationError("title required")

        async with get_db_orm() as s:
            group = BroadcastGroup(owner_id=actor.user_id, title=data.title)
            s.add(group)
            await s.flush()

            for t in data.targets:
                target_type = BroadcastTargetType(t.type)
                target_id = t.id

                if target_type == BroadcastTargetType.CHAT:
                    if not await s.get(Chat, target_id):
                        raise NotFoundError(f"chat {target_id} not found")
                elif target_type == BroadcastTargetType.USER:
                    if not await s.get(User, target_id):
                        raise NotFoundError(f"user {target_id} not found")

                exists = await s.scalar(
                    select(BroadcastGroupTarget).where(
                        BroadcastGroupTarget.group_id == group.id,
                        BroadcastGroupTarget.target_type == target_type,
                        BroadcastGroupTarget.target_id == target_id,
                    )
                )
                if exists:
                    continue

                s.add(BroadcastGroupTarget(
                    group_id=group.id,
                    target_type=target_type,
                    target_id=target_id,
                ))

            await s.flush()
            targets_count = await s.scalar(
                select(func.count()).select_from(BroadcastGroupTarget).where(
                    BroadcastGroupTarget.group_id == group.id
                )
            )
            return BroadcastGroupOut(
                id=group.id,
                title=group.title,
                targets_count=targets_count or 0,
                created_at=group.created_at,
            )

    async def get_broadcast_groups(
        self, actor: Actor, page: int, limit: int,
    ) -> BroadcastGroupsResponse:
        await self._require_sender(actor)
        async with get_db_orm() as s:
            limit = min(max(limit, 1), 100)
            stmt = (
                select(BroadcastGroup)
                .where(BroadcastGroup.owner_id == actor.user_id)
                .order_by(BroadcastGroup.created_at.desc())
            )
            total = await s.scalar(
                select(func.count()).select_from(BroadcastGroup).where(
                    BroadcastGroup.owner_id == actor.user_id
                )
            )
            rows = (await s.scalars(
                stmt.offset((page - 1) * limit).limit(limit)
            )).all()

            items = []
            for g in rows:
                targets_count = await s.scalar(
                    select(func.count()).select_from(BroadcastGroupTarget).where(
                        BroadcastGroupTarget.group_id == g.id
                    )
                )
                items.append(BroadcastGroupOut(
                    id=g.id,
                    title=g.title,
                    targets_count=targets_count or 0,
                    created_at=g.created_at,
                ))

            return BroadcastGroupsResponse(
                items=items, total=total or 0, page=page, limit=limit,
            )

    async def delete_broadcast_group(
        self, actor: Actor, group_id: uuid.UUID,
    ) -> None:
        await self._require_sender(actor)
        async with get_db_orm() as s:
            group = await s.get(BroadcastGroup, group_id)
            if not group:
                raise NotFoundError("broadcast group not found")
            if group.owner_id != actor.user_id and actor.role != UserRole.MODERATOR:
                raise ForbiddenError("not owner")

            await s.delete(group)
            await s.flush()

    # ---------- отправка ----------

    async def send_broadcast(
        self, actor: Actor, target: dict, text: str,
    ) -> BroadcastSentResponse:
        await self._require_sender(actor)
        if not text.strip():
            raise ValidationError("empty broadcast")

        async with get_db_orm() as s:
            b = Broadcast(
                sender_id=actor.user_id,
                text=text,
                status=BroadcastStatus.PENDING,
            )

            if target["type"] == "BROADCAST_GROUP":
                group_id = uuid.UUID(str(target["id"]))
                group = await s.get(BroadcastGroup, group_id)
                if not group:
                    raise NotFoundError("group not found")
                b.broadcast_group_id = group_id

            s.add(b)
            await s.flush()

            await self._process_broadcast(s, b, actor, target)

            return BroadcastSentResponse(status="sent", broadcast_id=b.id)

    async def _process_broadcast(
        self, s, b: Broadcast, actor: Actor, target: dict,
    ) -> None:
        b.status = BroadcastStatus.IN_PROGRESS
        await s.flush()

        if target["type"] == "BROADCAST_GROUP":
            rows = (await s.scalars(
                select(BroadcastGroupTarget).where(
                    BroadcastGroupTarget.group_id == b.broadcast_group_id
                )
            )).all()
            targets_list = [(r.target_type, r.target_id) for r in rows]
        else:
            targets_list = [(
                BroadcastTargetType(target["type"]),
                uuid.UUID(str(target["id"])),
            )]

        from services.messages import MessageService

        for ttype, tid in targets_list:
            try:
                chat_id: uuid.UUID | None = None
                if ttype == BroadcastTargetType.CHAT:
                    chat_id = tid
                elif ttype == BroadcastTargetType.USER:
                    chat_id = await self._get_or_create_dm(s, actor, tid)

                if chat_id:
                    msg = await MessageService.send_message(actor, chat_id, b.text)
                    s.add(BroadcastRecipient(
                        broadcast_id=b.id,
                        target_type=ttype,
                        target_id=tid,
                        message_id=msg.id,
                        status=RecipientStatus.SENT,
                    ))
                else:
                    s.add(BroadcastRecipient(
                        broadcast_id=b.id,
                        target_type=ttype,
                        target_id=tid,
                        status=RecipientStatus.FAILED,
                        error="cannot resolve chat",
                    ))
            except Exception as e:  # noqa: BLE001
                s.add(BroadcastRecipient(
                    broadcast_id=b.id,
                    target_type=ttype,
                    target_id=tid,
                    status=RecipientStatus.FAILED,
                    error=str(e)[:512],
                ))

        b.status = BroadcastStatus.COMPLETED
        b.completed_at = datetime.now(timezone.utc)
        await s.flush()

    # ---------- вспомогательное ----------

    async def _get_or_create_dm(
        self, s, actor: Actor, other_user_id: uuid.UUID,
    ) -> uuid.UUID | None:
        """
        Ищет существующий ЛС между actor и other_user_id.
        Если нет — создаёт через ChatService.
        """
        # 1. Поиск существующего ЛС
        chats_a = select(ChatMember.chat_id).where(
            ChatMember.user_id == actor.user_id,
            ChatMember.left_at.is_(None),
        )
        chats_b = select(ChatMember.chat_id).where(
            ChatMember.user_id == other_user_id,
            ChatMember.left_at.is_(None),
        )
        existing_id = await s.scalar(
            select(Chat.id).where(
                Chat.type == ChatType.DM,
                Chat.id.in_(chats_a.intersect(chats_b)),
            ).limit(1)
        )
        if existing_id:
            return existing_id

        # 2. Создаём через ChatService (он сам вернёт ChatCard с id)
        from services.chats import ChatService
        try:
            card = await ChatService.create_chat(
                actor=actor,
                chat_type="DM",
                title=None,
                group_name=None,
                member_ids=[other_user_id],
            )
            return card.id
        except Exception:  # noqa: BLE001
            return None


BroadcastService = BroadcastServiceTp()