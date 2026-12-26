from fastapi import APIRouter

from app.core.config import settings
from app.simulator.scheduler import simulator_scheduler
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health")
async def health_check():
    return {
        "status": "ok",
        "environment": settings.ENVIRONMENT,
        "ws_connections": ws_manager.active_connections_count,
        "redis_connected": ws_manager.redis_available,
        "simulator_leader": simulator_scheduler.is_leader,
        "gemini_configured": settings.has_gemini,
    }
