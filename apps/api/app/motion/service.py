from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, select

from app.authz.catalog import PermissionKey as P
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import UniverseAsset, UniverseEntity
from app.models.animation import (
    AnimationAssetLink,
    AnimationProject,
    AnimationVersion,
    CharacterMotionProfile,
    MotionFinding,
    MotionGeneration,
    RenderJob,
)
from app.motion import schemas as s
from app.stories.service import Desk
from app.visual import service as visual


def invalid(reason: str) -> AppError:
    return AppError("invalid_animation", reason, 422)


async def project(
    d: Desk,
    pid: UUID,
    expected: int | None = None,
    *,
    archived: bool = False,
    lock: bool = False,
) -> AnimationProject:
    q = select(AnimationProject).where(
        AnimationProject.id == pid, AnimationProject.universe_id == d.universe.id
    )
    p = await d.db.scalar(q.with_for_update(key_share=True) if lock else q)
    if not p or (p.archived_at and not archived):
        raise NotFoundError()
    if expected is not None and p.version != expected:
        raise ConflictError(
            "stale_version",
            "A newer animation version exists. Download your draft before reloading.",
        )
    return p


async def read(d: Desk, p: AnimationProject, version: int | None = None) -> s.Reel:
    reel = await d.db.scalar(
        select(AnimationVersion.reel).where(
            AnimationVersion.project_id == p.id,
            AnimationVersion.version == (p.version if version is None else version),
        )
    )
    if reel is None:
        raise NotFoundError()
    return s.Reel.model_validate(reel)


async def media(d: Desk, ids: set[UUID]) -> dict[UUID, UniverseAsset]:
    if not ids:
        return {}
    rows = await d.db.scalars(
        select(UniverseAsset)
        .where(
            UniverseAsset.id.in_(ids),
            UniverseAsset.universe_id == d.universe.id,
            UniverseAsset.deleted_at.is_(None),
        )
        .order_by(UniverseAsset.id)
        .with_for_update(read=True)
    )
    found = {a.id: a for a in rows}
    if found.keys() != ids:
        raise invalid("Choose available files from this universe")
    return found


async def cast(d: Desk, ids: set[UUID]) -> None:
    if not ids:
        return
    found = set(
        await d.db.scalars(
            select(UniverseEntity.id).where(
                UniverseEntity.id.in_(ids),
                UniverseEntity.universe_id == d.universe.id,
                UniverseEntity.entity_type == "character",
                UniverseEntity.deleted_at.is_(None),
            )
        )
    )
    if found != ids:
        raise invalid("Choose live characters from this universe")


def family(kind: str) -> tuple[str, ...]:
    if kind == "video":
        return ("video/",)
    if kind in ("dialogue", "sound", "music"):
        return ("audio/",)
    return ("image/",)


async def validate_and_link(d: Desk, p: AnimationProject, r: s.Reel) -> None:
    clips = [(t, c) for t in r.tracks for c in t.clips]
    await cast(
        d,
        {c.character_id for _, c in clips if c.character_id}
        | {i for shot in r.shots for i in shot.characters},
    )
    panels = {shot.panel_id for shot in r.shots if shot.panel_id}
    if panels:
        if not p.visual_project_id:
            raise invalid("Connect a visual production before using its panels")
        board = await visual.read(
            d, await visual.project(d, p.visual_project_id, archived=True)
        )
        previous = await read(d, p) if p.version else None
        current = {x.panel_id for x in previous.shots} if previous else set()
        if not panels <= {x.id for x in board.panels} | current:
            raise invalid("Choose panels from the connected visual production")
    ids = {c.asset_id for _, c in clips if c.asset_id}
    found = await media(d, ids | set(r.direction.references))
    for track, clip in clips:
        if clip.asset_id and not found[clip.asset_id].content_type.startswith(
            family(track.kind)
        ):
            raise invalid(f"{clip.title} does not suit a {track.kind} track")
    if any(
        not found[i].content_type.startswith("image/") for i in r.direction.references
    ):
        raise invalid("Style references must be images")
    pending = await d.db.scalars(
        select(MotionGeneration.shot_id).where(
            MotionGeneration.project_id == p.id,
            MotionGeneration.status.in_(["queued", "running", "pending"]),
            MotionGeneration.shot_id.is_not(None),
        )
    )
    if set(pending) - {shot.id for shot in r.shots}:
        raise ConflictError(
            "review_pending", "Review pending generations before removing their shots."
        )
    await d.db.execute(
        delete(AnimationAssetLink).where(AnimationAssetLink.project_id == p.id)
    )
    d.db.add_all(
        AnimationAssetLink(
            project_id=p.id, version=p.version + 1, author_id=d.actor, asset_id=key
        )
        for key in found
    )


async def snapshot(d: Desk, p: AnimationProject, r: s.Reel, note: str) -> s.ReelCard:
    await validate_and_link(d, p, r)
    p.title = r.title
    p.technique = r.technique
    p.version += 1
    d.db.add(
        AnimationVersion(
            project_id=p.id,
            version=p.version,
            author_id=d.actor,
            note=note,
            reel=r.model_dump(mode="json"),
        )
    )
    await d.db.commit()
    await d.db.refresh(p)
    return s.ReelCard.model_validate(p, from_attributes=True)


async def create(d: Desk, start: s.ReelStart) -> s.ReelCard:
    d.require(P.CONTENT_CREATE)
    story, source = start.story_id, None
    if start.visual_project_id:
        origin = await visual.project(d, start.visual_project_id)
        if story and origin.story_id and story != origin.story_id:
            raise invalid("That visual production adapts a different story")
        if origin.story_id:
            story, source = origin.story_id, origin.source_id
    if story and not source:
        await d.story(story)
        source = (await d.head(story, None))[1].id
    p = AnimationProject(
        universe_id=d.universe.id,
        organization_id=d.universe.organization_id,
        visual_project_id=start.visual_project_id,
        story_id=story,
        source_id=source,
        version=0,
        title=start.reel.title,
        technique=start.reel.technique,
        author_id=d.actor,
    )
    d.db.add(p)
    await d.db.flush()
    return await snapshot(d, p, start.reel, "Opened animation")


async def profiles(d: Desk) -> list[s.MotionProfileRead]:
    rows = await d.db.scalars(
        select(CharacterMotionProfile)
        .where(CharacterMotionProfile.universe_id == d.universe.id)
        .order_by(CharacterMotionProfile.created_at)
    )
    return [s.MotionProfileRead.model_validate(r, from_attributes=True) for r in rows]


async def save_profile(
    d: Desk, payload: s.MotionProfileInput, key: UUID | None = None
) -> s.MotionProfileRead:
    d.require(P.CONTENT_EDIT)
    await cast(d, {payload.character_id})
    approved = {r.id for r in await visual.references(d, {payload.character_id})}
    if not {v.reference_id for v in payload.model_sheet.views} <= approved:
        raise invalid("Model sheets need approved references from this character")
    if key:
        row = await d.db.scalar(
            select(CharacterMotionProfile)
            .where(
                CharacterMotionProfile.id == key,
                CharacterMotionProfile.universe_id == d.universe.id,
            )
            .with_for_update()
        )
        if not row:
            raise NotFoundError()
    else:
        row = CharacterMotionProfile(
            universe_id=d.universe.id,
            organization_id=d.universe.organization_id,
            author_id=d.actor,
        )
        d.db.add(row)
    data = payload.model_dump(mode="json")
    row.character_id = payload.character_id
    row.title = payload.title
    row.model_sheet = data["model_sheet"]
    row.motions = data["motions"]
    await d.db.commit()
    return s.MotionProfileRead.model_validate(row, from_attributes=True)


async def studio(d: Desk, p: AnimationProject) -> s.MotionStudio:
    cuts = await d.db.execute(
        select(
            AnimationVersion.version,
            AnimationVersion.note,
            AnimationVersion.author_id,
            AnimationVersion.created_at,
        )
        .where(AnimationVersion.project_id == p.id)
        .order_by(AnimationVersion.version.desc())
    )
    jobs = await d.db.scalars(
        select(MotionGeneration)
        .where(MotionGeneration.project_id == p.id)
        .order_by(MotionGeneration.created_at.desc())
    )
    renders = await d.db.scalars(
        select(RenderJob)
        .where(RenderJob.project_id == p.id)
        .order_by(RenderJob.created_at.desc())
    )
    findings = await d.db.scalars(
        select(MotionFinding)
        .where(MotionFinding.project_id == p.id)
        .order_by(MotionFinding.created_at.desc())
    )
    return s.MotionStudio(
        project=s.ReelCard.model_validate(p, from_attributes=True),
        reel=await read(d, p),
        cuts=[s.ReelCut.model_validate(c, from_attributes=True) for c in cuts],
        generations=[
            s.MotionTakeRead.model_validate(j, from_attributes=True) for j in jobs
        ],
        renders=[s.RenderRead.model_validate(j, from_attributes=True) for j in renders],
        findings=[
            s.MotionFindingRead.model_validate(f, from_attributes=True)
            for f in findings
        ],
        profiles=await profiles(d),
    )


async def flag(d: Desk, p: AnimationProject, f: s.FindingInput) -> None:
    d.require(P.CONTENT_EDIT, P.CONTENT_REVIEW)
    d.db.add(
        MotionFinding(
            project_id=p.id,
            author_id=d.actor,
            origin="Creator",
            **f.model_dump(),
        )
    )
    await d.db.commit()


async def decide(d: Desk, p: AnimationProject, c: s.MotionDecision) -> None:
    d.require(P.CONTENT_APPROVE)
    if c.action in ("archive", "reopen"):
        p.archived_at = datetime.now(UTC) if c.action == "archive" else None
    else:
        finding = await d.db.scalar(
            select(MotionFinding).where(
                MotionFinding.project_id == p.id, MotionFinding.id == c.target
            )
        )
        if not finding:
            raise NotFoundError()
        finding.status = {
            "dismiss": "dismissed",
            "accept": "accepted",
            "correct": "corrected",
        }[c.action]
        finding.decided_by = d.actor
    await d.db.commit()
