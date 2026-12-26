from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, select

from app.authz.catalog import PermissionKey as P
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import (
    CharacterVisualReference,
    StoryApproval,
    UniverseAsset,
    UniverseEntity,
)
from app.models.visual import (
    FrameJob,
    StyleProfile,
    VisualApproval,
    VisualAssetLink,
    VisualConsistencyReport,
    VisualCut,
    VisualProject,
)
from app.stories.schemas import Section
from app.stories.service import Desk
from app.visual import schemas as s


def invalid(reason: str) -> AppError:
    return AppError("invalid_production", reason, 422)


async def project(
    d: Desk,
    pid: UUID,
    expected: int | None = None,
    *,
    archived: bool = False,
    lock: bool = False,
) -> VisualProject:
    q = select(VisualProject).where(
        VisualProject.id == pid, VisualProject.universe_id == d.universe.id
    )
    p = await d.db.scalar(q.with_for_update(key_share=True) if lock else q)
    if not p or (p.archived_at and not archived):
        raise NotFoundError()
    if expected is not None and p.version != expected:
        raise ConflictError(
            "stale_version",
            "A newer production cut exists. Download your draft before reloading.",
        )
    return p


async def read(d: Desk, p: VisualProject, version: int | None = None) -> s.VisualBoard:
    board = await d.db.scalar(
        select(VisualCut.board).where(
            VisualCut.project_id == p.id,
            VisualCut.version == (version if version is not None else p.version),
        )
    )
    if board is None:
        raise NotFoundError()
    return s.VisualBoard.model_validate(board)


async def script(d: Desk, p: VisualProject) -> list[Section]:
    if not p.story_id:
        return []
    return await d.read(p.story_id, await d.version(p.story_id, p.source_id))


async def approved(d: Desk, p: VisualProject) -> list[UUID | None]:
    if not p.source_id:
        return []
    return list(
        await d.db.scalars(
            select(StoryApproval.item_id).where(StoryApproval.version_id == p.source_id)
        )
    )


async def assets(d: Desk, ids: set[UUID]) -> dict[UUID, UniverseAsset]:
    if not ids:
        return {}
    rows = await d.db.scalars(
        select(UniverseAsset)
        .where(
            UniverseAsset.id.in_(ids),
            UniverseAsset.universe_id == d.universe.id,
            UniverseAsset.deleted_at.is_(None),
            UniverseAsset.content_type.in_(
                ["image/png", "image/jpeg", "image/webp", "image/gif"]
            ),
        )
        .order_by(UniverseAsset.id)
        .with_for_update(read=True)
    )
    found = {a.id: a for a in rows}
    if found.keys() != ids:
        raise invalid("Choose available image assets from this universe")
    return found


async def references(d: Desk, characters: set[UUID]) -> list[CharacterVisualReference]:
    return list(
        await d.db.scalars(
            select(CharacterVisualReference)
            .join(UniverseAsset, UniverseAsset.id == CharacterVisualReference.asset_id)
            .where(
                CharacterVisualReference.character_id.in_(characters),
                CharacterVisualReference.universe_id == d.universe.id,
                CharacterVisualReference.approved,
                CharacterVisualReference.deleted_at.is_(None),
                UniverseAsset.deleted_at.is_(None),
                UniverseAsset.universe_id == d.universe.id,
            )
            .order_by(CharacterVisualReference.created_at.desc())
        )
    )


async def validate_and_link(d: Desk, p: VisualProject, b: s.VisualBoard) -> None:
    chars = (
        {r.character_id for r in b.looks}
        | {c.character_id for x in b.panels for c in x.cast}
        | {v.character_id for v in b.vault if v.character_id}
    )
    places = {i.location_id for i in b.scenes if i.location_id} | {
        v.location_id for v in b.vault if v.location_id
    }
    if chars or places:
        found = {
            key: kind
            for key, kind in await d.db.execute(
                select(UniverseEntity.id, UniverseEntity.entity_type).where(
                    UniverseEntity.universe_id == d.universe.id,
                    UniverseEntity.id.in_(chars | places),
                    UniverseEntity.deleted_at.is_(None),
                )
            )
        }
        if any(found.get(k) != "character" for k in chars) or any(
            found.get(k) not in ("world", "continent", "region", "location")
            for k in places
        ):
            raise invalid("Choose live cast and locations from this universe")
    locked_assets: set[UUID] = set()
    if any(r.references for r in b.looks):
        refs = {(a.character_id, a.id): a.asset_id for a in await references(d, chars)}
        if any(
            (r.character_id, ref) not in refs for r in b.looks for ref in r.references
        ):
            raise invalid(
                "Identity locks require approved references from that character"
            )
        locked_assets = {
            refs[r.character_id, ref] for r in b.looks for ref in r.references
        }
    ids = (
        locked_assets
        | set(b.direction.references)
        | {ref for panel in b.panels for ref in panel.references}
        | {panel.asset_id for panel in b.panels if panel.asset_id}
        | {
            layer.asset_id
            for page in b.pages
            for layer in page.layers
            if layer.asset_id
        }
        | {v.asset_id for v in b.vault}
        | {v.replaces for v in b.vault if v.replaces}
    )
    await assets(d, ids)
    await d.db.execute(
        delete(VisualAssetLink).where(VisualAssetLink.project_id == p.id)
    )
    d.db.add_all(
        VisualAssetLink(
            project_id=p.id, version=p.version + 1, author_id=d.actor, asset_id=key
        )
        for key in ids
    )
    sources = {sc.section_id for sc in b.scenes if sc.section_id}
    if sources and not sources <= {i.id for i in await script(d, p)}:
        raise invalid("Choose scenes from the pinned story revision")
    locks = await d.db.scalars(
        select(VisualApproval).where(
            VisualApproval.project_id == p.id, VisualApproval.released_at.is_(None)
        )
    )
    art = {x.id: x.asset_id for x in b.panels}
    pending = await d.db.scalars(
        select(FrameJob.panel_id).where(
            FrameJob.project_id == p.id,
            FrameJob.status.in_(["queued", "running", "pending"]),
        )
    )
    if any(k not in art for k in pending):
        raise ConflictError(
            "review_pending",
            "Finish reviewing pending frame jobs before removing their panels.",
        )
    if any(art.get(a.panel_id) != a.asset_id for a in locks):
        raise ConflictError(
            "art_locked", "Release approved artwork before removing or replacing it."
        )


async def snapshot(
    d: Desk, p: VisualProject, b: s.VisualBoard, note: str
) -> s.VisualCard:
    await validate_and_link(d, p, b)
    p.title = b.title
    p.format = b.format
    p.version += 1
    d.db.add(
        VisualCut(
            project_id=p.id,
            version=p.version,
            author_id=d.actor,
            note=note,
            board=b.model_dump(mode="json", exclude_defaults=True),
        )
    )
    await d.db.commit()
    return s.VisualCard.model_validate(p, from_attributes=True)


async def create(d: Desk, start: s.ProjectStart) -> s.VisualCard:
    d.require(P.CONTENT_CREATE)
    source = start.source_id
    if start.story_id:
        await d.story(start.story_id)
        if source:
            await d.version(start.story_id, source)
        else:
            source = (await d.head(start.story_id, None))[1].id
    elif source:
        raise invalid("Select a story first")
    p = VisualProject(
        universe_id=d.universe.id,
        organization_id=d.universe.organization_id,
        story_id=start.story_id,
        source_id=source,
        version=0,
        title=start.board.title,
        format=start.board.format,
        author_id=d.actor,
    )
    d.db.add(p)
    await d.db.flush()
    return await snapshot(d, p, start.board, "Opened production")


async def studio(
    d: Desk,
    p: VisualProject,
    model: str | None,
    conditioning: bool,
    editing: bool,
    vision: bool,
) -> s.VisualStudio:
    history = await d.db.execute(
        select(
            VisualCut.version, VisualCut.note, VisualCut.author_id, VisualCut.created_at
        )
        .where(VisualCut.project_id == p.id, VisualCut.version <= p.version)
        .order_by(VisualCut.version.desc())
    )
    locks = await d.db.scalars(
        select(VisualApproval).where(
            VisualApproval.project_id == p.id, VisualApproval.released_at.is_(None)
        )
    )
    jobs = await d.db.scalars(
        select(FrameJob)
        .where(FrameJob.project_id == p.id)
        .order_by(FrameJob.created_at.desc())
    )
    issues = await d.db.scalars(
        select(VisualConsistencyReport)
        .where(VisualConsistencyReport.project_id == p.id)
        .order_by(VisualConsistencyReport.created_at.desc())
    )
    styles = await d.db.scalars(
        select(StyleProfile)
        .where(StyleProfile.universe_id == p.universe_id)
        .order_by(StyleProfile.created_at.desc())
    )
    return s.VisualStudio(
        project=s.VisualCard.model_validate(p, from_attributes=True),
        board=await read(d, p),
        cuts=[s.ProductionCut.model_validate(c, from_attributes=True) for c in history],
        approvals=[s.LockRead.model_validate(a, from_attributes=True) for a in locks],
        jobs=[s.JobRead.model_validate(j, from_attributes=True) for j in jobs],
        findings=[s.IssueRead.model_validate(f, from_attributes=True) for f in issues],
        profiles=[
            s.StyleRead.model_validate(st, from_attributes=True) for st in styles
        ],
        approved_sections=await approved(d, p),
        image_model=model,
        conditioning=conditioning,
        editing=editing,
        vision=vision,
    )


async def decide(d: Desk, p: VisualProject, c: s.VisualDecision) -> None:
    meta = dict(project_id=p.id, version=p.version, author_id=d.actor)
    if c.action == "flag":
        d.require(P.CONTENT_EDIT, P.CONTENT_REVIEW)
    else:
        d.require(P.CONTENT_APPROVE)
    if c.action in ("archive", "reopen"):
        p.archived_at = datetime.now(UTC) if c.action == "archive" else None
    elif c.action in ("lock", "unlock", "flag"):
        panel = next((i for i in (await read(d, p)).panels if i.id == c.target), None)
        if not panel:
            raise NotFoundError()
        lock = await d.db.scalar(
            select(VisualApproval).where(
                VisualApproval.project_id == p.id,
                VisualApproval.panel_id == panel.id,
                VisualApproval.released_at.is_(None),
            )
        )
        if c.action == "flag" and c.note.strip():
            d.db.add(
                VisualConsistencyReport(
                    **meta,
                    panel_id=panel.id,
                    origin="Creator",
                    evidence=c.note,
                    remedy="Review against the approved reference",
                )
            )
        elif c.action == "lock" and not lock and panel.asset_id:
            await assets(d, {panel.asset_id})
            d.db.add(VisualApproval(**meta, panel_id=panel.id, asset_id=panel.asset_id))
        elif c.action == "unlock" and lock:
            lock.released_at = datetime.now(UTC)
            lock.released_by = d.actor
        else:
            raise invalid("Check the current panel, artwork and review state")
    elif c.action in ("dismiss", "accept", "correct"):
        finding = await d.db.scalar(
            select(VisualConsistencyReport).where(
                VisualConsistencyReport.project_id == p.id,
                VisualConsistencyReport.id == c.target,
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
    else:
        raise invalid("Unknown review operation")
    await d.db.commit()
