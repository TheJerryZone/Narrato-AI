import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from app.ai.factory import build_ai_registry
from app.ai.images import build_image_provider
from app.ai.speech import build_speech_provider
from app.ai.video import build_video_provider
from app.api.health import router as health_router
from app.api.v1.router import router as v1_router
from app.auth.rate_limit import build_rate_limiter
from app.core.config import Settings, get_settings
from app.core.errors import install_exception_handlers
from app.core.logging import configure_logging
from app.core.request_context import request_id_middleware
from app.db.session import make_engine, make_session_factory
from app.email.factory import build_email_sender
from app.motion import jobs as motion
from app.sound import jobs as sound
from app.storage.factory import build_storage
from app.visual.frames import worker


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
        application.state.rate_limiter = build_rate_limiter(redis_client)
        application.state.email_sender = build_email_sender(configured_settings)
        application.state.storage = build_storage(configured_settings)
        application.state.ai_registry = build_ai_registry(configured_settings)
        application.state.image_provider = build_image_provider(configured_settings)
        application.state.image_last_error = None
        application.state.frame_signal = asyncio.Event()
        queue = (
            asyncio.create_task(worker(application))
            if application.state.image_provider
            else None
        )
        application.state.motion_signals = {
            kind: asyncio.Event() for kind in ("generate", "render")
        }
        tasks = [
            asyncio.create_task(motion.worker(application, kind))
            for kind in application.state.motion_signals
            if configured_settings.motion_workers
        ]
        application.state.speech_signal = asyncio.Event()
        application.state.audio_exports = asyncio.Semaphore(2)
        application.state.publication_exports = asyncio.Semaphore(2)
        if application.state.speech_provider and configured_settings.motion_workers:
            tasks.append(asyncio.create_task(sound.worker(application)))
        if queue:
            tasks.append(queue)
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if redis_client is not None:
                await redis_client.aclose()
            await engine.dispose()

    application = FastAPI(
        title="Narrato API",
        version="0.1.0",
        openapi_tags=[
            {"name": "health", "description": "Service health and readiness."},
            {"name": "identity", "description": "Current authenticated identity."},
            {
                "name": "auth",
                "description": "Registration, sessions, and password recovery.",
            },
            {
                "name": "organizations",
                "description": "B2B organization profiles and assets.",
            },
            {"name": "members", "description": "Organization roles and membership."},
            {"name": "invitations", "description": "Organization invitations."},
            {"name": "universes", "description": "Story universe management."},
            {
                "name": "architect",
                "description": "Universe Architect entities, relationships, timeline, graph, and insights.",
            },
            {
                "name": "atlas",
                "description": "Living Atlas maps, layers, and features.",
            },
            {"name": "assets", "description": "Universe visual assets and documents."},
            {"name": "transfer", "description": "Universe export and import."},
            {
                "name": "ai",
                "description": "AI worldbuilding generation, suggestions, and Universe Intelligence.",
            },
            {"name": "activity", "description": "Workspace and organization activity."},
        ],
        lifespan=lifespan,
    )
    application.state.settings = configured_settings
    application.state.ai_registry = build_ai_registry(configured_settings)
    application.state.image_provider = build_image_provider(configured_settings)
    application.state.image_last_error = None
    application.state.video_provider = build_video_provider(configured_settings)
    application.state.motion_errors = {}
    application.state.speech_provider = build_speech_provider(configured_settings)
    application.state.speech_last_error = None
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
