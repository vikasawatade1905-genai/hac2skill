"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.agents.fleet_agent import fleet_loop
from app.agents.monitoring_agent import monitoring_loop
from app.api.routes_dashboard import router as dashboard_router
from app.api.routes_health import router as health_router
from app.api.routes_operations import router as operations_router
from app.api.routes_requests import router as requests_router
from app.api.ws import router as ws_router
from app.config import get_settings
from app.core.logging import get_logger
from app.seed.seed_data import seed_database

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database seed, start supervised background loops, and shut down cleanly."""
    settings = get_settings()
    seed_database()
    if not settings.is_serverless:
        fleet_loop.start()
        monitoring_loop.start()
    logger.info("AEGIS Swarm initialized (serverless=%s).", settings.is_serverless)
    try:
        yield
    finally:
        if not settings.is_serverless:
            await monitoring_loop.stop()
            await fleet_loop.stop()
        logger.info("AEGIS Swarm background loops stopped.")


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application with middleware and routers."""
    settings = get_settings()
    if settings.is_serverless:
        seed_database()
    app = FastAPI(
        title="AEGIS Swarm — Autonomous Emergency Response & Supply Chain Logistics",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        """Attach defensive security headers and prevent unhandled trace leaks."""
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
            response = JSONResponse(status_code=500, content={"detail": "Internal server error"})
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none';"
        return response

    app.include_router(health_router)
    app.include_router(dashboard_router)
    app.include_router(requests_router)
    app.include_router(operations_router)
    app.include_router(ws_router)

    if not settings.is_serverless:
        dist_dir = Path(__file__).resolve().parents[2] / "frontend" / "dist"
        if dist_dir.exists():
            app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="frontend")

    return app


app = create_app()
