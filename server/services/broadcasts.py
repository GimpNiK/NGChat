import uuid
from datetime import datetime, timezone
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from models import (
    Broadcast, BroadcastGroup, BroadcastGroupTarget, BroadcastRecipient,
    BroadcastStatus, BroadcastTargetType, RecipientStatus, UserRole, Chat, User,
)
from errors import NotFoundError, ForbiddenError, ValidationError, ConflictError
from auth_context import Actor
from events import EventPublisher
from messages import MessageService
from chats import ChatService

class BroadcastService:
    def __init__(self, session: Session, messages: MessageService, chats: ChatService, events: EventPublisher):
        self.s = session
        self.messages = messages
        self.chats = chats
        self.events = events

    def _require_sender(self, actor: Actor):
        if actor.role not in (UserRole.TEACHER, UserRole.SUPER_TEACHER):
            raise ForbiddenError("teacher or dean only")

    def _get_group(self, group_id: uuid.UUID) -> BroadcastGroup:
        group = self.s.get(BroadcastGroup, group_id)
        if not group:
            raise NotFoundError("broadcast group not found")
        return group

    def create_broadcast_group(self, actor: Actor, title: str, targets: list[dict]) -> BroadcastGroup:
        self._require_sender(actor)
        if not title.strip():
            raise ValidationError("title required")
        group = BroadcastGroup(owner_id=actor.user_id, title=title)
        self.s.add(group)
        self.s.flush()
        for t in targets:
            self._add_target(group.id, BroadcastTargetType(t["type"]), uuid.UUID(str(t["id"])))
        self.s.commit()
        return group

    def update_broadcast_group(self, actor: Actor, group_id: uuid.UUID, title: str | None) -> BroadcastGroup:
        group = self._get_group(group_id)
        if group.owner_id != actor.user_id:
            raise ForbiddenError("not owner")
        if title is not None:
            group.title = title
        self.s.commit()
        return group

    def delete_broadcast_group(self, actor: Actor, group_id: uuid.UUID) -> None:
        group = self._get_group(group_id)
        if group.owner_id != actor.user_id:
            raise ForbiddenError("not owner")
        self.s.delete(group)
        self.s.commit()

    def get_broadcast_groups(self, actor: Actor, page: int, limit: int):
        limit = min(max(limit, 1), 100)
        stmt = select(BroadcastGroup).where(BroadcastGroup.owner_id == actor.user_id).order_by(BroadcastGroup.created_at.desc())
        total = self.s.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = self.s.scalars(stmt.offset((page - 1) * limit).limit(limit)).all()
        return rows, total

    def get_broadcast_group_by_id(self, actor: Actor, group_id: uuid.UUID):
        group = self._get_group(group_id)
        if group.owner_id != actor.user_id:
            raise ForbiddenError("not owner")
        targets = self.s.scalars(
            select(BroadcastGroupTarget).where(BroadcastGroupTarget.group_id == group_id)
        ).all()
        return group, targets

    def add_target_to_broadcast_group(self, actor: Actor, group_id: uuid.UUID,
                                      target_type: BroadcastTargetType, target_id: uuid.UUID) -> BroadcastGroupTarget:
        group = self._get_group(group_id)
        if group.owner_id != actor.user_id:
            raise ForbiddenError("not owner")
        return self._add_target(group_id, target_type, target_id)

    def _add_target(self, group_id, target_type, target_id) -> BroadcastGroupTarget:
        if target_type == BroadcastTargetType.CHAT:
            if not self.s.get(Chat, target_id):
                raise NotFoundError("chat not found")
        elif target_type == BroadcastTargetType.USER:
            if not self.s.get(User, target_id):
                raise NotFoundError("user not found")
        existing = self.s.scalar(
            select(BroadcastGroupTarget).where(
                BroadcastGroupTarget.group_id == group_id,
                BroadcastGroupTarget.target_type == target_type,
                BroadcastGroupTarget.target_id == target_id,
            )
        )
        if existing:
            raise ConflictError("target already added")
        target = BroadcastGroupTarget(group_id=group_id, target_type=target_type, target_id=target_id)
        self.s.add(target)
        self.s.commit()
        return target

    def remove_target_from_broadcast_group(self, actor: Actor, group_id: uuid.UUID, target_id: uuid.UUID) -> None:
        group = self._get_group(group_id)
        if group.owner_id != actor.user_id:
            raise ForbiddenError("not owner")
        target = self.s.scalar(
            select(BroadcastGroupTarget).where(
                BroadcastGroupTarget.group_id == group_id,
                BroadcastGroupTarget.target_id == target_id,
            )
        )
        if not target:
            raise NotFoundError("target not found")
        self.s.delete(target)
        self.s.commit()

    def send_broadcast(self, actor: Actor, target: dict, text: str) -> Broadcast:
        self._require_sender(actor)
        if not text.strip():
            raise ValidationError("empty broadcast")
        b = Broadcast(sender_id=actor.user_id, text=text, status=BroadcastStatus.PENDING)
        if target["type"] == "BROADCAST_GROUP":
            group = self._get_group(uuid.UUID(str(target["id"])))
            if group.owner_id != actor.user_id:
                raise ForbiddenError("not owner")
            b.broadcast_group_id = group.id
        self.s.add(b)
        self.s.flush()
        self.s.commit()
        self._process(b.id, actor, target)
        return b

    def _process(self, broadcast_id: uuid.UUID, actor: Actor, target: dict) -> None:
        b = self.s.get(Broadcast, broadcast_id)
        b.status = BroadcastStatus.IN_PROGRESS
        self.s.commit()

        targets: list[tuple[BroadcastTargetType, uuid.UUID]] = []
        if target["type"] == "BROADCAST_GROUP":
            rows = self.s.scalars(
                select(BroadcastGroupTarget).where(BroadcastGroupTarget.group_id == uuid.UUID(str(target["id"])))
            ).all()
            targets = [(r.target_type, r.target_id) for r in rows]
        else:
            targets = [(BroadcastTargetType(target["type"]), uuid.UUID(str(target["id"])))]

        failed = 0
        for ttype, tid in targets:
            try:
                if ttype == BroadcastTargetType.CHAT:
                    msg = self.messages.send_message(actor, tid, b.text)
                    self.s.add(BroadcastRecipient(
                        broadcast_id=b.id, target_type=ttype, target_id=tid,
                        message_id=msg.id, status=RecipientStatus.SENT,
                    ))
                elif ttype == BroadcastTargetType.USER:
                    dm = self._ensure_dm(actor.user_id, tid)
                    msg = self.messages.send_message(actor, dm.id, b.text)
                    self.s.add(BroadcastRecipient(
                        broadcast_id=b.id, target_type=ttype, target_id=tid,
                        message_id=msg.id, status=RecipientStatus.SENT,
                    ))
                self.s.commit()
                self.events.broadcast_status_changed(b.id, BroadcastStatus.IN_PROGRESS, tid)
            except Exception as exc:  # noqa: BLE001
                failed += 1
                self.s.add(BroadcastRecipient(
                    broadcast_id=b.id, target_type=ttype, target_id=tid,
                    status=RecipientStatus.FAILED, error=str(exc)[:512],
                ))
                self.s.commit()

        b.status = BroadcastStatus.COMPLETED if failed == 0 else BroadcastStatus.FAILED
        b.completed_at = datetime.now(timezone.utc)
        self.s.commit()
        self.events.broadcast_completed(b.id, b.status)

    def _ensure_dm(self, a: uuid.UUID, b: uuid.UUID) -> Chat:
        # упрощённо: ищем DM с двумя участниками
        rows = self.s.execute(
            select(Chat.id)
            .join(__import__("models").ChatMember)
            .where(Chat.type == __import__("models").ChatType.DM, __import__("models").ChatMember.user_id.in_([a, b]))
            .group_by(Chat.id)
            .having(func.count(__import__("models").ChatMember.id) == 2)
        ).all()
        if rows:
            return self.s.get(Chat, rows[0][0])
        chat = self.chats.create_chat(
            Actor(a, UserRole.TEACHER), __import__("models").ChatType.DM, None, None, [a, b]
        )
        return chat

    def get_broadcast_status(self, actor: Actor, broadcast_id: uuid.UUID) -> dict:
        b = self.s.get(Broadcast, broadcast_id)
        if not b:
            raise NotFoundError("broadcast not found")
        if b.sender_id != actor.user_id and actor.role not in (UserRole.SUPER_TEACHER, UserRole.MODERATOR):
            raise ForbiddenError("not allowed")
        rows = self.s.scalars(
            select(BroadcastRecipient).where(BroadcastRecipient.broadcast_id == broadcast_id)
        ).all()
        return {
            "broadcast_id": str(broadcast_id),
            "status": b.status.value,
            "recipients": [
                {"type": r.target_type.value, "target_id": str(r.target_id),
                 "status": r.status.value, "error": r.error}
                for r in rows
            ],
        }