import uuid
from sqlalchemy import select, or_
from storage import User, Chat, ChatMember, UserRole
from schemas.actor import Actor
from services.errors import ValidationError
from storage import get_db_orm
class SearchService:
    async def search(self, actor: Actor, query: str) -> dict:
        if not query or len(query.strip()) < 2:
            return {"users": [], "chats": []}
        
        q = f"%{query.strip()}%"
        async with get_db_orm() as s:
            # 1. Ищем пользователей по ФИО
            users_stmt = (
                select(User)
                .where(User.full_name.ilike(q), User.is_active == True)
                .limit(10)
            )
            users = (await s.scalars(users_stmt)).all()
            users_data = [{"id": str(u.id), "full_name": u.full_name, "role": u.role.value} for u in users]

            # 2. Ищем чаты, в которых состоит текущий пользователь, по названию или группе
            chats_stmt = (
                select(Chat)
                .join(ChatMember, ChatMember.chat_id == Chat.id)
                .where(
                    ChatMember.user_id == actor.user_id,
                    ChatMember.left_at.is_(None),
                    or_(Chat.title.ilike(q))
                )
                .limit(10)
            )
            chats = (await s.scalars(chats_stmt)).all()
            chats_data = [
                {
                    "id": str(c.id), 
                    "title": c.title  or "ЛС", 
                    "type": c.type.value
                } for c in chats
            ]

            return {"users": users_data, "chats": chats_data}

search_service = SearchService()