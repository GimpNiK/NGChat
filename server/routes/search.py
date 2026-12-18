# routes/search.py
from fastapi import APIRouter, Depends, Query

from schemas.actor import Actor
from schemas.search import SearchResponse
from core.deps import get_current_actor
from services.search import search_service

router = APIRouter()


@router.get("/", response_model=SearchResponse)
async def search(
    q: str = Query(..., min_length=2, description="Поисковый запрос"),
    actor: Actor = Depends(get_current_actor),
):
    return await search_service.search(actor, q)