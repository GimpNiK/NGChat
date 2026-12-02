from auth_context import Actor
from sqlalchemy.orm import Session

class SearchService:
    def __init__(self, session: Session):
        self.s = session

    def search(self, actor: Actor, query: str, scope: str, page: int, limit: int) -> dict:
        # заглушка
        return {"status": "not_implemented", "items": [], "total": 0}