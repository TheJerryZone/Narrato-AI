import asyncio
import shutil
from dataclasses import asdict
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select

from app.ai.factory import get_optional_ai_provider
from app.ai.provider import LLMProvider
from app.api.v1.ai import enforce_ai_limits
from app.api.v1.stories import scope
from app.authz.catalog import PermissionKey as P
from app.core.errors import ConflictError, NotFoundError, ServiceUnavailableError
from app.models import CharacterVisualReference, UniverseAsset
from app.models.animation import AnimationProject, RenderJob
from app.motion import jobs, planning
from app.motion import schemas as s
from app.motion import service as svc
from app.motion.styles import MODES
from app.schemas.common import API_ERROR_RESPONSES
from app.stories.service import Desk

router = APIRouter(
    prefix="/universes/{universe_id}/motion",
    tags=["motion production"],
    responses=API_ERROR_RESPONSES,
)

PRIVATE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def access(d: Desk = Depends(scope)) -> Desk:
    d.require(P.ASSETS_READ)
    return d


@router.get("")
async def reels(d: Desk = Depends(access)) -> list[s.ReelCard]:
    rows = await d.db.scalars(
        select(AnimationProject)
        .where(AnimationProject.universe_id == d.universe.id)
        .order_by(AnimationProject.updated_at.desc())
    )
    return [s.ReelCard.model_validate(p, from_attributes=True) for p in rows]


@router.post("", status_code=201)
async def start_reel(payload: s.ReelStart, d: Desk = Depends(access)) -> s.ReelCard:
    return await svc.create(d, payload)


@router.get("/profiles")
async def motion_profiles(d: Desk = Depends(access)) -> list[s.MotionProfileRead]:
    return await svc.profiles(d)


@router.post("/profiles", status_code=201)
async def create_motion_profile(
    payload: s.MotionProfileInput, d: Desk = Depends(access)
) -> s.MotionProfileRead:
    return await svc.save_profile(d, payload)


@router.put("/profiles/{key}")
async def update_motion_profile(
    key: UUID, payload: s.MotionProfileInput, d: Desk = Depends(access)
) -> s.MotionProfileRead:
    return await svc.save_profile(d, payload, key)


@router.get("/tools")
async def motion_tools(
    request: Request,
    d: Desk = Depends(access),
    provider: LLMProvider | None = Depends(get_optional_ai_provider),
) -> s.MotionTools:
    image, video = request.app.state.image_provider, request.app.state.video_provider
    errors = request.app.state.motion_errors

    def entry(
        kind: Literal["image", "video", "planning", "inspection", "voice"],
        source: object | None,
        capabilities: dict[str, Any],
    ) -> s.ProviderRead:
        return s.ProviderRead(
            kind=kind,
            provider=getattr(source, "name", None),
            model=getattr(source, "model", None),
            configured=source is not None,
            capabilities=capabilities,
            last_error=errors.get(kind),
        )

    ffmpeg = shutil.which("ffmpeg")
    rows = await d.db.scalars(
        select(CharacterVisualReference)
        .join(UniverseAsset, UniverseAsset.id == CharacterVisualReference.asset_id)
        .where(
            CharacterVisualReference.universe_id == d.universe.id,
            CharacterVisualReference.approved,
            CharacterVisualReference.deleted_at.is_(None),
            UniverseAsset.deleted_at.is_(None),
        )
        .order_by(CharacterVisualReference.created_at)
    )
    return s.MotionTools(
        references=[
            s.ApprovedReference(
                id=x.id,
                character_id=x.character_id,
                asset_id=x.asset_id,
                slot=x.slot.value,
                look_label=x.look_label,
            )
            for x in rows
        ],
        styles=[s.StyleModeRead(key=k, **asdict(m)) for k, m in MODES.items()],
        providers=[
            entry(
                "image",
                image,
                {
                    "references": getattr(image, "conditioning", False),
                    "negative_prompt": False,
                    "formats": ["image/png"],
                },
            ),
            entry("video", video, asdict(video.capabilities) if video else {}),
            entry("planning", provider, {}),
            entry(
                "inspection",
                provider if getattr(provider, "vision", False) else None,
                {},
            ),
            s.ProviderRead(
                kind="render",
                provider="ffmpeg",
                model=None,
                configured=bool(ffmpeg),
                capabilities={"formats": ["video/mp4", "image/gif"]},
            ),
            entry("voice", None, {}),
        ],
    )


@router.get("/{pid}")
async def reel(pid: UUID, d: Desk = Depends(access)) -> s.MotionStudio:
    return await svc.studio(d, await svc.project(d, pid, archived=True))


@router.get("/{pid}/cuts/{version}")
async def reel_cut(pid: UUID, version: int, d: Desk = Depends(access)) -> s.Reel:
    return await svc.read(d, await svc.project(d, pid), version)


@router.post("/{pid}/cuts")
async def save_reel(
    pid: UUID, payload: s.ReelSave, d: Desk = Depends(access)
) -> s.ReelCard:
    d.require(P.CONTENT_EDIT)
    p = await svc.project(d, pid, payload.version, lock=True)
    return await svc.snapshot(d, p, payload.reel, payload.note)


@router.post("/{pid}/findings", status_code=204)
async def flag_motion(
    pid: UUID, payload: s.FindingInput, d: Desk = Depends(access)
) -> None:
    await svc.flag(d, await svc.project(d, pid, payload.version), payload)


@router.post("/{pid}/review", status_code=204)
async def review_motion(
    pid: UUID, payload: s.MotionDecision, d: Desk = Depends(access)
) -> None:
    p = await svc.project(
        d, pid, payload.version, lock=True, archived=payload.action == "reopen"
    )
    await svc.decide(d, p, payload)


@router.post("/{pid}/brief")
async def draft_brief(
    pid: UUID, payload: s.GenerationInput, d: Desk = Depends(access)
) -> s.GenerationBrief:
    p = await svc.project(d, pid)
    return await jobs.brief(
        d, await svc.read(d, p, payload.version), payload.kind, payload.shot_id
    )


@router.post("/{pid}/generations", status_code=202)
async def start_generation(
    pid: UUID, payload: s.GenerationInput, request: Request, d: Desk = Depends(access)
) -> s.MotionTakeRead:
    d.require(P.CONTENT_EDIT)
    state = request.app.state
    provider = state.video_provider if payload.kind == "video" else state.image_provider
    if not provider:
        raise ServiceUnavailableError(
            "ai_unavailable", f"No {payload.kind} provider is configured on this server"
        )
    p = await svc.project(d, pid, payload.version, lock=True)
    job = await jobs.prepare(d, p, payload, provider)
    await enforce_ai_limits(request, d.actor, d.universe.organization_id)
    d.db.add(job)
    await d.db.commit()
    state.motion_signals["generate"].set()
    return s.MotionTakeRead.model_validate(job, from_attributes=True)


@router.get("/{pid}/generations/{key}")
async def preview_generation(
    pid: UUID, key: UUID, request: Request, d: Desk = Depends(access)
) -> Response:
    await svc.project(d, pid)
    job = await jobs.generation(d, pid, key)
    if job.status != "pending":
        raise NotFoundError()
    data = await asyncio.to_thread(request.app.state.storage.get, jobs.stored(job))
    return Response(data, media_type=jobs.MIME[job.kind], headers=PRIVATE)


@router.post("/{pid}/generations/{key}/review", status_code=204)
async def review_generation(
    pid: UUID,
    key: UUID,
    payload: s.GenerationDecision,
    request: Request,
    d: Desk = Depends(access),
) -> None:
    p = await svc.project(d, pid)
    await jobs.decide(d, p, key, payload.approve, request.app.state.storage)


@router.post("/{pid}/renders", status_code=202)
async def start_render(
    pid: UUID, payload: s.RenderInput, request: Request, d: Desk = Depends(access)
) -> s.RenderRead:
    d.require(P.CONTENT_EDIT)
    p = await svc.project(d, pid, lock=True)
    reel = await svc.read(d, p, payload.version)
    start, end = jobs.trimmed(reel, payload.start, payload.end)
    if payload.kind == "gif" and (end - start > 30000 or payload.height > 480):
        raise svc.invalid("GIF exports are limited to 30 seconds and 480p")
    active = await d.db.scalar(
        select(RenderJob.id)
        .where(
            RenderJob.project_id == p.id, RenderJob.status.in_(["queued", "running"])
        )
        .limit(1)
    )
    if active:
        raise ConflictError("render_active", "A render is already in progress")
    job = RenderJob(
        project_id=p.id,
        version=payload.version,
        author_id=d.actor,
        status="queued",
        settings=payload.model_dump(exclude={"version"}),
    )
    d.db.add(job)
    await d.db.commit()
    request.app.state.motion_signals["render"].set()
    return s.RenderRead.model_validate(job, from_attributes=True)


async def render_job(d: Desk, pid: UUID, key: UUID) -> RenderJob:
    await svc.project(d, pid, archived=True)
    job = await d.db.scalar(
        select(RenderJob).where(RenderJob.project_id == pid, RenderJob.id == key)
    )
    if not job:
        raise NotFoundError()
    return job


@router.delete("/{pid}/renders/{key}", status_code=204)
async def cancel_render(pid: UUID, key: UUID, d: Desk = Depends(access)) -> None:
    d.require(P.CONTENT_EDIT)
    job = await render_job(d, pid, key)
    await d.db.refresh(job, with_for_update=True)
    if job.status not in ("queued", "running"):
        raise ConflictError(message="This render has already finished")
    job.status = "cancelled"
    await d.db.commit()


@router.get("/{pid}/renders/{key}/file")
async def download_render(
    pid: UUID, key: UUID, request: Request, d: Desk = Depends(access)
) -> Response:
    job = await render_job(d, pid, key)
    if job.status != "done" or not job.storage_key:
        raise NotFoundError()
    data = await asyncio.to_thread(request.app.state.storage.get, job.storage_key)
    kind = job.settings["kind"]
    return Response(
        data,
        media_type="image/gif" if kind == "gif" else "video/mp4",
        headers={
            **PRIVATE,
            "Content-Disposition": f'attachment; filename="narrato-{key}.{kind}"',
        },
    )


@router.post("/{pid}/plan")
async def plan_motion(
    pid: UUID,
    payload: s.PlanInput,
    request: Request,
    d: Desk = Depends(access),
    provider: LLMProvider | None = Depends(get_optional_ai_provider),
) -> s.PlanReply:
    d.require(P.CONTENT_EDIT)
    p = await svc.project(d, pid, payload.version)
    if provider:
        await enforce_ai_limits(request, d.actor, d.universe.organization_id)
    return await planning.plan(d, p, payload, provider)


@router.post("/{pid}/inspect")
async def inspect_motion(
    pid: UUID,
    payload: s.InspectInput,
    request: Request,
    d: Desk = Depends(access),
    provider: LLMProvider | None = Depends(get_optional_ai_provider),
) -> s.InspectReply:
    d.require(P.CONTENT_EDIT, P.CONTENT_REVIEW)
    p = await svc.project(d, pid, payload.version)
    if provider and (payload.clip_id or payload.generation_id):
        await enforce_ai_limits(request, d.actor, d.universe.organization_id)
    return await planning.inspect(d, p, payload, provider, request.app.state.storage)
