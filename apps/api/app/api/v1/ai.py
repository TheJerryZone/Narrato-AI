"""AI worldbuilding generation, suggestion approval, and Universe Intelligence routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.factory import get_ai_provider
from app.ai.images import ImageProvider
from app.ai.provider import LLMProvider
from app.ai.worldbuilding import (
    approve_suggestion,
    approve_suggestions_batch,
    ask_universe_intelligence,
    get_generation_detail,
    list_generations,
    list_suggestions,
    reject_suggestion,
    run_generation,
)
from app.auth.dependencies import get_principal
from app.auth.principal import Principal
from app.auth.rate_limit import rate_limit_key
from app.authz.catalog import PermissionKey
from app.authz.service import resolve_universe_access
from app.core.errors import AppError
from app.db.session import get_db_session
from app.models.enums import AIGenerationKind, AISuggestionStatus, CanonStatus
from app.schemas.architect import (
    AIStatusResponse,
    AskRequest,
    AskResponse,
    BatchApproveResult,
    GenerationCreate,
    GenerationDetail,
    GenerationRead,
    GenerationResponse,
    SuggestionApprove,
    SuggestionApproveBatch,
    SuggestionRead,
    SuggestionReject,
)
from app.schemas.common import API_ERROR_RESPONSES

router = APIRouter(tags=["ai"], responses=API_ERROR_RESPONSES)


async def enforce_ai_limits(request: Request, user_id: UUID, org_id: UUID) -> None:
    limiter = request.app.state.rate_limiter
    user_limit = await limiter.hit(rate_limit_key("ai_user", str(user_id)), 30, 3600)
    if not user_limit.allowed:
        raise AppError(
            "rate_limited",
            "Hourly AI generation limit reached; please wait before retrying",
            429,
            headers={"Retry-After": str(user_limit.retry_after_s)},
        )
    org_limit = await limiter.hit(rate_limit_key("ai_org", str(org_id)), 200, 86400)
    if not org_limit.allowed:
        raise AppError(
            "rate_limited",
            "Daily organization AI limit reached",
            429,
            headers={"Retry-After": str(org_limit.retry_after_s)},
        )


@router.get("/ai/status", response_model=AIStatusResponse)
async def read_ai_status(
    request: Request,
    _: Principal = Depends(get_principal),
) -> AIStatusResponse:
    settings = request.app.state.settings
    registry = request.app.state.ai_registry
    image_provider: ImageProvider | None = request.app.state.image_provider
    provider_name = settings.ai_default_provider
    available = bool(provider_name and provider_name in registry.configured_names())
    return AIStatusResponse(
        available=available,
        provider=provider_name if available else None,
        model=settings.gemini_model if available else None,
        image_available=image_provider is not None,
        image_model=image_provider.model if image_provider else None,
        image_last_error=request.app.state.image_last_error,
    )


@router.post(
    "/universes/{universe_id}/ai/generations",
    response_model=GenerationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_generation(
    universe_id: UUID,
    payload: GenerationCreate,
    request: Request,
    principal: Principal = Depends(get_principal),
    provider: LLMProvider = Depends(get_ai_provider),
    session: AsyncSession = Depends(get_db_session),
) -> GenerationResponse:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_CREATE
    )
    await enforce_ai_limits(request, principal.user_id, access.universe.organization_id)
    return await run_generation(
        session,
        provider=provider,
        universe=access.universe,
        payload=payload,
        actor_user_id=principal.user_id,
    )


@router.post(
    "/universes/{universe_id}/intelligence/ask",
    response_model=AskResponse,
)
async def post_ask(
    universe_id: UUID,
    payload: AskRequest,
    request: Request,
    principal: Principal = Depends(get_principal),
    provider: LLMProvider = Depends(get_ai_provider),
    session: AsyncSession = Depends(get_db_session),
) -> AskResponse:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_CREATE
    )
    await enforce_ai_limits(request, principal.user_id, access.universe.organization_id)
    return await ask_universe_intelligence(
        session,
        provider=provider,
        universe=access.universe,
        payload=payload,
        actor_user_id=principal.user_id,
    )


@router.get(
    "/universes/{universe_id}/ai/generations",
    response_model=list[GenerationRead],
)
async def read_generations(
    universe_id: UUID,
    kind: AIGenerationKind | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=50),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[GenerationRead]:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    return await list_generations(session, access.universe.id, kind=kind, limit=limit)


@router.get(
    "/universes/{universe_id}/ai/generations/{generation_id}",
    response_model=GenerationDetail,
)
async def read_generation_detail(
    universe_id: UUID,
    generation_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> GenerationDetail:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    return await get_generation_detail(session, access.universe.id, generation_id)


@router.get(
    "/universes/{universe_id}/ai/suggestions",
    response_model=list[SuggestionRead],
)
async def read_suggestions(
    universe_id: UUID,
    status_filter: AISuggestionStatus | None = Query(default=None, alias="status"),
    generation_id: UUID | None = Query(default=None),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[SuggestionRead]:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    return await list_suggestions(
        session,
        access.universe.id,
        status=status_filter,
        generation_id=generation_id,
    )


@router.post(
    "/universes/{universe_id}/ai/suggestions/{suggestion_id}/approve",
    response_model=SuggestionRead,
)
async def post_approve_suggestion(
    universe_id: UUID,
    suggestion_id: UUID,
    payload: SuggestionApprove = SuggestionApprove(),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> SuggestionRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_APPROVE
    )
    return await approve_suggestion(
        session,
        universe=access.universe,
        suggestion_id=suggestion_id,
        edited_payload=payload.edited_payload,
        canon_status=payload.canon_status or CanonStatus.DRAFT,
        actor_user_id=principal.user_id,
        can_approve=True,
    )


@router.post(
    "/universes/{universe_id}/ai/suggestions/approve-batch",
    response_model=BatchApproveResult,
)
async def post_approve_batch(
    universe_id: UUID,
    payload: SuggestionApproveBatch,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> BatchApproveResult:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_APPROVE
    )
    return await approve_suggestions_batch(
        session,
        universe=access.universe,
        suggestion_ids=payload.suggestion_ids,
        canon_status=payload.canon_status or CanonStatus.DRAFT,
        actor_user_id=principal.user_id,
        can_approve=True,
    )


@router.post(
    "/universes/{universe_id}/ai/suggestions/{suggestion_id}/reject",
    response_model=SuggestionRead,
)
async def post_reject_suggestion(
    universe_id: UUID,
    suggestion_id: UUID,
    payload: SuggestionReject = SuggestionReject(),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> SuggestionRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_APPROVE
    )
    return await reject_suggestion(
        session,
        universe=access.universe,
        suggestion_id=suggestion_id,
        note=payload.note,
        actor_user_id=principal.user_id,
    )
