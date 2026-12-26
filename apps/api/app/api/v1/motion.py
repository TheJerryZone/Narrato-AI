from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.v1.stories import scope
from app.authz.catalog import PermissionKey as P
from app.models.animation import AnimationProject
from app.motion import schemas as s
from app.motion import service as svc
from app.schemas.common import API_ERROR_RESPONSES
from app.stories.service import Desk

router = APIRouter(
    prefix="/universes/{universe_id}/motion",
    tags=["motion production"],
    responses=API_ERROR_RESPONSES,
)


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
async def motion_profiles(d: Desk = Depends(access)) -> list[s.ProfileRead]:
    return await svc.profiles(d)


@router.post("/profiles", status_code=201)
async def create_motion_profile(
    payload: s.ProfileInput, d: Desk = Depends(access)
) -> s.ProfileRead:
    return await svc.save_profile(d, payload)


@router.put("/profiles/{key}")
async def update_motion_profile(
    key: UUID, payload: s.ProfileInput, d: Desk = Depends(access)
) -> s.ProfileRead:
    return await svc.save_profile(d, payload, key)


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
