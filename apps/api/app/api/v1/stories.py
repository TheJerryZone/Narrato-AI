from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.factory import get_optional_ai_provider
from app.ai.provider import LLMProvider
from app.api.v1.ai import enforce_ai_limits
from app.auth.dependencies import get_principal
from app.auth.principal import Principal
from app.authz.catalog import PermissionKey
from app.authz.service import resolve_universe_access
from app.db.session import get_db_session
from app.models import Story
from app.schemas.common import API_ERROR_RESPONSES
from app.stories import schemas as s
from app.stories.intelligence import write
from app.stories.service import Desk

router = APIRouter(
    prefix="/universes/{universe_id}/stories",
    tags=["stories"],
    responses=API_ERROR_RESPONSES,
)


async def scope(
    universe_id: UUID,
    principal: Principal = Depends(get_principal),
    db: AsyncSession = Depends(get_db_session),
) -> Desk:
    access = await resolve_universe_access(
        db, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    return Desk(
        db, access.universe, principal.user_id, access.workspace_access.permissions
    )


@router.get("")
async def list_stories(d: Desk = Depends(scope)) -> list[s.Card]:
    rows = await d.db.scalars(
        select(Story)
        .where(Story.universe_id == d.universe.id)
        .order_by(Story.updated_at.desc())
    )
    return [s.Card.model_validate(r, from_attributes=True) for r in rows]


@router.post("", status_code=201)
async def create_story(payload: s.Manuscript, d: Desk = Depends(scope)) -> s.Card:
    return await d.create(payload.items)


@router.get("/{story_id}")
async def get_story(
    story_id: UUID, branch_id: UUID | None = None, d: Desk = Depends(scope)
) -> s.Studio:
    return await d.studio(story_id, branch_id)


@router.get("/{story_id}/versions/{version_id}")
async def get_snapshot(
    story_id: UUID, version_id: UUID, d: Desk = Depends(scope)
) -> s.Manuscript:
    await d.story(story_id)
    return s.Manuscript(
        items=await d.read(story_id, await d.version(story_id, version_id))
    )


@router.post("/{story_id}/changes")
async def change_story(
    story_id: UUID, payload: s.Change, d: Desk = Depends(scope)
) -> s.Stamp:
    return await d.change(story_id, payload)


@router.post("/{story_id}/writing")
async def story_writing(
    request: Request,
    story_id: UUID,
    payload: s.WritingRequest,
    d: Desk = Depends(scope),
    provider: LLMProvider | None = Depends(get_optional_ai_provider),
) -> s.Answer:
    if provider:
        d.require(PermissionKey.CONTENT_EDIT, PermissionKey.CONTENT_REVIEW)
        await enforce_ai_limits(request, d.actor, d.universe.organization_id)
    return await write(d, story_id, payload, provider)
