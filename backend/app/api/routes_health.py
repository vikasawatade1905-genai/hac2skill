"""Health check endpoint reporting service and dependency status."""

from datetime import datetime, timezone
from fastapi import APIRouter

from app.config import get_settings

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check() -> dict:
    """Return overall service health and external dependency mode."""
    settings = get_settings()
    return {
        "status": "ok",
        "app_mode": settings.APP_MODE,
        "ai_mode": "AI" if settings.ai_enabled else "FALLBACK",
        "auto_dispatch": settings.AUTO_DISPATCH,
        "sim_speed": settings.SIM_SPEED,
        "dependencies": {
            "gemini": "live" if settings.ai_enabled else "fallback",
            "open_meteo": "live",
            "osrm": "live",
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
