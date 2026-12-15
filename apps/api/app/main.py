from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from app.api.health import router as health_router
from app.api.v1.router import router as v1_router
from app.core.config import Settings, get_settings
from app.core.errors import install_exception_handlers
from app.core.logging import configure_logging
from app.core.request_context import request_id_middleware
from app.db.session import make_engine, make_session_factory


def create_app(settings: Settings | None = None) -> FastAPI:
    configured_settings = settings or get_settings()
    configure_logging(configured_settings.log_level)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        engine = make_engine(configured_settings.database_url)
        redis_client = (
            Redis.from_url(configured_settings.redis_url, decode_responses=True)
            if configured_settings.redis_url
            else None
        )
        application.state.settings = configured_settings
        application.state.engine = engine
        application.state.session_factory = make_session_factory(engine)
        application.state.redis = redis_client
        try:
            yield
        finally:
            if redis_client is not None:
                await redis_client.aclose()
            await engine.dispose()

    application = FastAPI(
        title="Narrato API",
        version="0.1.0",
        openapi_tags=[
            {"name": "health", "description": "Service health and readiness."},
            {"name": "identity", "description": "Current authenticated identity."},
            {"name": "universes", "description": "Story universe management."},
            {"name": "activity", "description": "Workspace audit activity."},
        ],
        lifespan=lifespan,
    )
    application.state.settings = configured_settings
    application.include_router(health_router)
    application.include_router(v1_router)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=configured_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    application.middleware("http")(request_id_middleware)
    install_exception_handlers(application)
    return application


app = create_app()
