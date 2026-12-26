from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select

from app.ai.factory import get_optional_ai_provider
from app.ai.images import ImageProvider, get_image_provider
from app.ai.provider import LLMProvider
from app.api.v1.ai import enforce_ai_limits
from app.api.v1.stories import scope
from app.authz.catalog import PermissionKey as P
from app.models.visual import ExportJob, StyleProfile, VisualProject
from app.schemas.common import API_ERROR_RESPONSES
from app.stories.service import Desk
from app.visual import direction, frames
from app.visual import schemas as s
from app.visual import service as svc

router = APIRouter(
    prefix="/universes/{universe_id}/visual",
    tags=["visual production"],
    responses=API_ERROR_RESPONSES,
)


def access(d: Desk = Depends(scope)) -> Desk:
    d.require(P.ASSETS_READ)
    return d


@router.get("")
async def productions(d: Desk = Depends(access)) -> list[s.VisualCard]:
    rows = await d.db.scalars(
        select(VisualProject)
        .where(VisualProject.universe_id == d.universe.id)
        .order_by(VisualProject.updated_at.desc())
    )
    return [s.VisualCard.model_validate(p, from_attributes=True) for p in rows]


@router.post("", status_code=201)
async def start_production(
    payload: s.ProjectStart, d: Desk = Depends(access)
) -> s.VisualCard:
    return await svc.create(d, payload)


@router.post("/styles", status_code=201)
async def store_style(
    payload: s.ProfileInput, d: Desk = Depends(access)
) -> s.StyleRead:
    d.require(P.CONTENT_EDIT)
    await svc.assets(d, set(payload.direction.references))
    profile = StyleProfile(
        universe_id=d.universe.id,
        organization_id=d.universe.organization_id,
        title=payload.title,
        direction=payload.direction.model_dump(mode="json"),
        author_id=d.actor,
    )
    d.db.add(profile)
    await d.db.commit()
    return s.StyleRead.model_validate(profile, from_attributes=True)


@router.get("/{pid}")
async def production(
    request: Request,
    pid: UUID,
    d: Desk = Depends(access),
    provider: LLMProvider | None = Depends(get_optional_ai_provider),
) -> s.VisualStudio:
    p = await svc.project(d, pid)
    image = request.app.state.image_provider
    return await svc.studio(
        d,
        p,
        image.model if image else None,
        getattr(image, "conditioning", False),
        getattr(image, "editing", False),
        getattr(provider, "vision", False),
    )


@router.get("/{pid}/cuts/{version}")
async def production_cut(
    pid: UUID, version: int, d: Desk = Depends(access)
) -> s.VisualBoard:
    return await svc.read(d, await svc.project(d, pid), version)


@router.post("/{pid}/cuts")
async def save_production(
    pid: UUID, payload: s.BoardSave, d: Desk = Depends(access)
) -> s.VisualCard:
    d.require(P.CONTENT_EDIT)
    p = await svc.project(d, pid, payload.version, lock=True)
    return await svc.snapshot(d, p, payload.board, payload.note)


@router.post("/{pid}/review", status_code=204)
async def review_production(
    pid: UUID, payload: s.VisualDecision, request: Request, d: Desk = Depends(access)
) -> None:
    p = await svc.project(
        d, pid, payload.version, lock=True, archived=payload.action == "reopen"
    )
    if payload.action in ("approve", "reject"):
        await frames.decide(d, p, payload, request.app.state.storage)
    else:
        await svc.decide(d, p, payload)


@router.post("/{pid}/exports", status_code=204)
async def record_export(
    pid: UUID, payload: s.ExportRecord, d: Desk = Depends(access)
) -> None:
    p = await svc.project(d, pid)
    if payload.version > p.version:
        raise svc.invalid("Unknown production revision")
    d.db.add(ExportJob(project_id=p.id, author_id=d.actor, **payload.model_dump()))
    await d.db.commit()


@router.post("/{pid}/frames", status_code=202)
async def start_frame(
    pid: UUID,
    payload: s.FrameInput,
    request: Request,
    d: Desk = Depends(access),
    provider: ImageProvider = Depends(get_image_provider),
) -> s.JobRead:
    d.require(P.CONTENT_EDIT)
    p = await svc.project(d, pid, payload.version, lock=True)
    job = await frames.prepare(d, p, payload, provider)
    await enforce_ai_limits(request, d.actor, d.universe.organization_id)
    d.db.add(job)
    await d.db.commit()
    request.app.state.frame_signal.set()
    return s.JobRead.model_validate(job, from_attributes=True)


@router.get("/{pid}/frames/{job_id}")
async def preview_frame(
    pid: UUID, job_id: UUID, request: Request, d: Desk = Depends(access)
) -> Response:
    await svc.project(d, pid)
    data = await frames.preview(d, pid, job_id, request.app.state.storage)
    return Response(
        data,
        media_type="image/png",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/{pid}/direct")
async def production_assistant(
    pid: UUID,
    payload: s.DirectionRequest,
    request: Request,
    d: Desk = Depends(access),
    provider: LLMProvider | None = Depends(get_optional_ai_provider),
) -> s.DirectionReply:
    d.require(P.CONTENT_EDIT, P.CONTENT_REVIEW)
    p = await svc.project(d, pid, payload.version)
    if payload.task != "guardian" and provider:
        await enforce_ai_limits(request, d.actor, d.universe.organization_id)
    return await direction.direct(d, p, payload, provider, request.app.state.storage)
