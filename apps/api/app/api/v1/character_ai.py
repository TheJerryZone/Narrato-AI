"""AI assistance for characters. Every result waits for the creator's approval."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request, status

from app.ai import characters as ai
from app.ai.character_images import generate_reference
from app.ai.factory import get_ai_provider, get_optional_ai_provider
from app.ai.images import ImageProvider, get_image_provider
from app.ai.provider import LLMProvider
from app.api.v1.ai import enforce_ai_limits
from app.api.v1.characters import CREATE, UPLOAD, Scope, scoped
from app.characters import schemas as s
from app.core.errors import AppError
from app.schemas.common import API_ERROR_RESPONSES

router = APIRouter(
    prefix="/universes/{universe_id}",
    tags=["character intelligence"],
    responses=API_ERROR_RESPONSES,
)


async def limit(request: Request, scope: Scope) -> None:
    await enforce_ai_limits(request, scope.user_id, scope.universe.organization_id)


@router.post(
    "/character-concepts",
    response_model=s.DevelopResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_character_concept(
    payload: s.ConceptRequest,
    request: Request,
    scope: Scope = Depends(scoped(CREATE)),
    provider: LLMProvider = Depends(get_ai_provider),
) -> s.DevelopResponse:
    await limit(request, scope)
    return await ai.generate_concept(
        scope.session,
        provider=provider,
        universe=scope.universe,
        payload=payload,
        actor_user_id=scope.user_id,
    )


@router.post(
    "/characters/{character_id}/develop",
    response_model=s.DevelopResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_develop_character(
    character_id: UUID,
    payload: s.DevelopRequest,
    request: Request,
    scope: Scope = Depends(scoped(CREATE)),
    provider: LLMProvider = Depends(get_ai_provider),
) -> s.DevelopResponse:
    await limit(request, scope)
    return await ai.develop_character(
        scope.session,
        provider=provider,
        universe=scope.universe,
        character_id=character_id,
        payload=payload,
        actor_user_id=scope.user_id,
    )


@router.post("/characters/{character_id}/ask", response_model=s.CharacterAnswer)
async def post_ask_character(
    character_id: UUID,
    payload: s.CharacterAskRequest,
    request: Request,
    scope: Scope = Depends(scoped(CREATE)),
    provider: LLMProvider = Depends(get_ai_provider),
) -> s.CharacterAnswer:
    await limit(request, scope)
    return await ai.ask_character(
        scope.session,
        provider=provider,
        universe=scope.universe,
        character_id=character_id,
        payload=payload,
        actor_user_id=scope.user_id,
    )


@router.post(
    "/characters/{character_id}/dialogue",
    response_model=list[s.DialogueSampleRead],
    status_code=status.HTTP_201_CREATED,
)
async def post_character_dialogue(
    character_id: UUID,
    payload: s.DialogueRequest,
    request: Request,
    scope: Scope = Depends(scoped(CREATE)),
    provider: LLMProvider = Depends(get_ai_provider),
) -> list[s.DialogueSampleRead]:
    await limit(request, scope)
    return await ai.generate_dialogue(
        scope.session,
        provider=provider,
        universe=scope.universe,
        character_id=character_id,
        payload=payload,
        actor_user_id=scope.user_id,
    )


@router.post(
    "/interactions",
    response_model=s.InteractionRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_interaction(
    payload: s.SimulationRequest,
    request: Request,
    scope: Scope = Depends(scoped(CREATE)),
    provider: LLMProvider = Depends(get_ai_provider),
) -> s.InteractionRead:
    await limit(request, scope)
    return await ai.simulate_interaction(
        scope.session,
        provider=provider,
        universe=scope.universe,
        payload=payload,
        actor_user_id=scope.user_id,
    )


@router.post(
    "/characters/{character_id}/consistency-reports",
    response_model=s.ReportRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_consistency_report(
    character_id: UUID,
    payload: s.GuardianRequest,
    request: Request,
    scope: Scope = Depends(scoped(CREATE)),
    provider: LLMProvider | None = Depends(get_optional_ai_provider),
) -> s.ReportRead:
    if provider is not None:
        await limit(request, scope)
    return await ai.run_guardian(
        scope.session,
        provider=provider,
        universe=scope.universe,
        character_id=character_id,
        payload=payload,
        actor_user_id=scope.user_id,
    )


@router.post(
    "/characters/{character_id}/images",
    response_model=s.VisualReferenceRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_character_image(
    character_id: UUID,
    payload: s.ImageRequest,
    request: Request,
    scope: Scope = Depends(scoped(UPLOAD)),
    provider: ImageProvider = Depends(get_image_provider),
) -> s.VisualReferenceRead:
    await limit(request, scope)
    try:
        reference = await generate_reference(
            scope.session,
            provider=provider,
            storage=request.app.state.storage,
            universe=scope.universe,
            character_id=character_id,
            payload=payload,
            actor_user_id=scope.user_id,
        )
    except AppError as exc:
        if exc.code.startswith("ai_"):
            request.app.state.image_last_error = exc.message
        raise
    request.app.state.image_last_error = None
    return reference
