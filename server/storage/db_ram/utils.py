import asyncio
from .redis_client import redis 
import logging
from config import settings
from .ws_connect import WS_Connect

logger = logging.getLogger(__name__)


WS = WS_Connect(redis)


async def _cleanup_loop() -> None:
    """Периодически чистит осиротевшие сокеты."""
    while True:
        await asyncio.sleep(settings.CLEANUP_INTERVAL_LOCAL_SOCKETS_SEC)
        try:
            removed = await WS.cleanup_stale_sockets()
            if removed:
                logger.info("cleanup_stale_sockets: closed %d stale sockets", removed)
        except Exception:
            logger.exception("cleanup_stale_sockets failed")

async def run_ws_server():
    """Запускает listen() и фоновую чистку сокетов."""
    listen_task = asyncio.create_task(WS.listen())
    cleanup_task = asyncio.create_task(_cleanup_loop())
    return listen_task, cleanup_task