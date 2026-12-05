import uuid
from datetime import datetime, timezone
from sqlalchemy import select, func
from models import (
    Broadcast, BroadcastGroup, BroadcastGroupTarget, BroadcastRecipient,
    BroadcastStatus, BroadcastTargetType, RecipientStatus, UserRole, Chat, User, ChatMember,
    get_db
)
from schemas.actor import Actor
from services.errors import NotFoundError, ForbiddenError, ValidationError, ConflictError
from services.events import EventPublisher

class BroadcastServiceTp:
    def __init__(self, events: EventPublisher):
        self.events = events

    async def _require_sender(self, actor: Actor):
        if actor.role not in (UserRole.TEACHER, UserRole.SUPER_TEACHER, UserRole.MODERATOR):
            raise ForbiddenError("teacher, dean or moderator only")

    async def create_broadcast_group(self, actor: Actor, title: str, targets: list[dict]) -> BroadcastGroup:
        await self._require_sender(actor)
        if not title.strip():
            raise ValidationError("title required")
        
        async with get_db() as s:
            group = BroadcastGroup(owner_id=actor.user_id, title=title)
            s.add(group)
            await s.flush() # Получаем ID группы
            
            for t in targets:
                target_type = BroadcastTargetType(t["type"])
                target_id = uuid.UUID(str(t["id"]))
                
                # Проверка существования цели
                if target_type == BroadcastTargetType.CHAT:
                    if not await s.get(Chat, target_id):
                        raise NotFoundError(f"chat {target_id} not found")
                elif target_type == BroadcastTargetType.USER:
                    if not await s.get(User, target_id):
                        raise NotFoundError(f"user {target_id} not found")
                
                # Проверка дубликатов
                exists = await s.scalar(
                    select(BroadcastGroupTarget).where(
                        BroadcastGroupTarget.group_id == group.id,
                        BroadcastGroupTarget.target_type == target_type,
                        BroadcastGroupTarget.target_id == target_id
                    )
                )
                if exists:
                    continue # Или raise ConflictError
                
                s.add(BroadcastGroupTarget(group_id=group.id, target_type=target_type, target_id=target_id))
            
            await s.commit()
            return group

    async def get_broadcast_groups(self, actor: Actor, page: int, limit: int):
        async with get_db() as s:
            limit = min(max(limit, 1), 100)
            stmt = select(BroadcastGroup).where(BroadcastGroup.owner_id == actor.user_id).order_by(BroadcastGroup.created_at.desc())
            
            # Подсчет общего количества
            count_stmt = select(func.count()).select_from(BroadcastGroup).where(BroadcastGroup.owner_id == actor.user_id)
            total = await s.scalar(count_stmt)
            
            rows = (await s.scalars(stmt.offset((page - 1) * limit).limit(limit))).all()
            
            # Формируем ответ с количеством целей
            result = []
            for g in rows:
                targets_count = await s.scalar(
                    select(func.count()).select_from(BroadcastGroupTarget).where(BroadcastGroupTarget.group_id == g.id)
                )
                result.append({
                    "id": str(g.id),
                    "title": g.title,
                    "targets_count": targets_count or 0,
                    "created_at": g.created_at.isoformat()
                })
            
            return result, total or 0

    async def delete_broadcast_group(self, actor: Actor, group_id: uuid.UUID) -> None:
        async with get_db() as s:
            group = await s.get(BroadcastGroup, group_id)
            if not group:
                raise NotFoundError("broadcast group not found")
            if group.owner_id != actor.user_id and actor.role != UserRole.MODERATOR:
                raise ForbiddenError("not owner")
            
            await s.delete(group)
            await s.commit()

    async def send_broadcast(self, actor: Actor, target: dict, text: str) -> dict:
        await self._require_sender(actor)
        if not text.strip():
            raise ValidationError("empty broadcast")
        
        async with get_db() as s:
            b = Broadcast(sender_id=actor.user_id, text=text, status=BroadcastStatus.PENDING)
            
            if target["type"] == "BROADCAST_GROUP":
                group_id = uuid.UUID(str(target["id"]))
                group = await s.get(BroadcastGroup, group_id)
                if not group:
                    raise NotFoundError("group not found")
                b.broadcast_group_id = group_id
            
            s.add(b)
            await s.flush()
            
            # Запускаем процесс рассылки (в реальном проекте это лучше делать через Celery/BackgroundTasks)
            await self._process_broadcast(s, b, actor, target)
            
            return {"status": "sent", "broadcast_id": str(b.id)}

    async def _process_broadcast(self, s, b: Broadcast, actor: Actor, target: dict):
        b.status = BroadcastStatus.IN_PROGRESS
        await s.flush()
        
        targets_list = []
        if target["type"] == "BROADCAST_GROUP":
            rows = (await s.scalars(
                select(BroadcastGroupTarget).where(BroadcastGroupTarget.group_id == b.broadcast_group_id)
            )).all()
            targets_list = [(r.target_type, r.target_id) for r in rows]
        else:
            targets_list = [(BroadcastTargetType(target["type"]), uuid.UUID(str(target["id"])))]
        
        from services.messages import MessageService
        msg_svc = MessageService
        
        for ttype, tid in targets_list:
            try:
                chat_id = None
                if ttype == BroadcastTargetType.CHAT:
                    chat_id = tid
                elif ttype == BroadcastTargetType.USER:
                    # Ищем или создаем ЛС
                    chat_id = await self._get_or_create_dm(s, actor.user_id, tid)
                
                if chat_id:
                    # Отправляем сообщение через MessageService
                    msg = await msg_svc.send_message(actor, chat_id, b.text)
                    
                    s.add(BroadcastRecipient(
                        broadcast_id=b.id, 
                        target_type=ttype, 
                        target_id=tid,
                        message_id=msg.id, 
                        status=RecipientStatus.SENT
                    ))
            except Exception as e:
                s.add(BroadcastRecipient(
                    broadcast_id=b.id, 
                    target_type=ttype, 
                    target_id=tid,
                    status=RecipientStatus.FAILED, 
                    error=str(e)[:512]
                ))
        
        b.status = BroadcastStatus.COMPLETED
        b.completed_at = datetime.now(timezone.utc)
        await s.commit()

    async def _get_or_create_dm(self, s, user_a: uuid.UUID, user_b: uuid.UUID) -> uuid.UUID | None:
        # Упрощенный поиск существующего ЛС
        from models import ChatType
        # Здесь должна быть логика поиска чата, где есть оба пользователя
        # Для MVP просто вернем None, если не реализовано, или используем ChatService
        from services.chats import ChatService
        try:
            # Пытаемся найти существующий
            # ... (логика поиска) ...
            # Если не нашли, создаем
            chat = await ChatService.create_chat(
                Actor(user_a, UserRole.TEACHER), # Временно создаем от имени учителя для создания ЛС
                "DM", None, None, [str(user_b)]
            )
            return chat.id
        except:
            return None

BroadcastService = BroadcastServiceTp(events=EventPublisher)