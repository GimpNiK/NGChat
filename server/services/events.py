# services/events.py
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from storage import WS
from schemas.event import (
    MessageOut,
    UserStatus,
    WsUserStatusChanged,
    WsUserProfileUpdated,
    WsChatCreated,
    WsChatUpdated,
    WsChatMembersChanged,
    WsChatDeleted,
    WsMessageNew,
    WsMessageEdited,
    WsMessageDeleted,
    WsMessageRead,
)



class EventPublisherTp:
    """
    Публикует события в Redis Pub/Sub -> WS_Connect.listen() -> сокеты пользователя.

    Правила:
      * ЧАСТЫЕ события — type + минимальный payload для in-place патча.
        Клиент НЕ делает REST-запросов.
      * РЕДКИЕ события — ТОЛЬКО type + идентификаторы, нужные чтобы
        сформировать REST-запрос. Клиент сам знает, что запросить
        по типу события.
    """

    @staticmethod
    def _dump(model) -> dict:
        return model.model_dump(mode="json")

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    # ---------- пользователи ----------

    async def user_status_changed(self,user_id: uuid.UUID,status: UserStatus,last_seen_at: datetime | None = None,subscribers: list[uuid.UUID] | None = None,) -> None:
        event = self._dump(WsUserStatusChanged(
            user_id=user_id,
            status=status,
            last_seen_at=last_seen_at,
        ))
        for uid in (subscribers or []):
            await WS.sendByUserId(uuid.UUID(str(uid)), event)

    async def user_profile_updated(self, user_id: uuid.UUID) -> None:
        event = self._dump(WsUserProfileUpdated(user_id=user_id))
        await WS.sendByUserId(uuid.UUID(str(user_id)), event)

    # алиас под вызов в users.py
    user_updated = user_profile_updated

    # ---------- чаты ----------

    async def chat_created(self,chat_id: uuid.UUID, members: list[uuid.UUID] | None = None,) -> None:
        event = self._dump(WsChatCreated(chat_id=chat_id))
        for uid in (members or []):
            await WS.sendByUserId(uuid.UUID(str(uid)), event)

    async def chat_updated(self, chat_id: uuid.UUID) -> None:
        members = await self._chat_members(chat_id)
        event = self._dump(WsChatUpdated(chat_id=chat_id))
        for uid in members:
            await WS.sendByUserId(uuid.UUID(str(uid)), event)

    async def chat_members_changed(self, chat_id: uuid.UUID) -> None:
        members = await self._chat_members(chat_id)
        event = self._dump(WsChatMembersChanged(chat_id=chat_id))
        for uid in members:
            await WS.sendByUserId(uuid.UUID(str(uid)), event)

    async def chat_deleted(self, chat_id: uuid.UUID) -> None:
        members = await self._chat_members(chat_id)
        event = self._dump(WsChatDeleted(chat_id=chat_id))
        for uid in members:
            await WS.sendByUserId(uuid.UUID(str(uid)), event)

    # ---------- сообщения (ЧАСТЫЕ — с данными) ----------

    async def new_message(
        self,
        chat_id: uuid.UUID,
        message_id: uuid.UUID,
        author_id: uuid.UUID,
        text: str,
        created_at: datetime,
        *,
        author_role: str | None = None,
        reply_to_id: uuid.UUID | None = None,
        recipients: list[uuid.UUID] | None = None,
        seq: int | None = None,
        recipient_statuses: list | None = None,   # ← новое: list[RecipientStatusOut]
    ) -> None:
        """
        ЧАСТОЕ: сообщение целиком для in-place отрисовки.
        recipient_statuses — статусы получателей (PENDING/SENT/READ),
        чтобы фронт сразу показал ✓ / ✓✓.
        """
        msg_out = MessageOut(
            id=message_id,
            chat_id=chat_id,
            author_id=author_id,
            author_role=author_role or "SYSTEM",
            reply_to_id=reply_to_id,
            seq=seq or 0,
            text=text,
            status="SENT",
            is_deleted=False,
            created_at=created_at,
            recipients=recipient_statuses or [],
        )
        event = self._dump(WsMessageNew(chat_id=chat_id, message=msg_out))
        targets = recipients if recipients is not None else await self._chat_members(chat_id)
        for uid in (set(targets) | {author_id}):
            await WS.sendByUserId(uuid.UUID(str(uid)), event)

    async def message_edited(self,chat_id: uuid.UUID,message_id: uuid.UUID,*,text: str,edited_at: datetime | None = None,) -> None:
        event = self._dump(WsMessageEdited(
            chat_id=chat_id,
            message_id=message_id,
            text=text,
            edited_at=edited_at or self._now(),
        ))
        members = await self._chat_members(chat_id)
        for uid in members:
            await WS.sendByUserId(uuid.UUID(str(uid)), event)

    async def message_deleted(self,chat_id: uuid.UUID, message_id: uuid.UUID,) -> None:
        event = self._dump(WsMessageDeleted(
            chat_id=chat_id,
            message_id=message_id,
        ))
        members = await self._chat_members(chat_id)
        for uid in members:
            await WS.sendByUserId(uuid.UUID(str(uid)), event)

    async def message_read(self,chat_id: uuid.UUID,message_id: uuid.UUID,user_id: uuid.UUID,) -> None:
        event = self._dump(WsMessageRead(
            chat_id=chat_id,
            message_id=message_id,
            user_id=user_id,
        ))
        members = await self._chat_members(chat_id)
        for uid in members:
            await WS.sendByUserId(uuid.UUID(str(uid)), event)

    # ---------- вспомогательное ----------

    @staticmethod
    async def _chat_members(chat_id: uuid.UUID) -> list[uuid.UUID]:
        from sqlalchemy import select
        from storage import get_db_orm
        from storage.db_orm import ChatMember

        async with get_db_orm() as s:
            rows = (await s.scalars(
                select(ChatMember.user_id).where(
                    ChatMember.chat_id == chat_id,
                    ChatMember.left_at.is_(None),
                )
            )).all()
            return list(rows)


EventPublisher = EventPublisherTp()