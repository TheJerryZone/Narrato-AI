import asyncio
import io
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request, Response
from PIL import Image, ImageOps
from sqlalchemy import ColumnElement, Date, and_, case, cast, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.sound import EXPORT_BYTES, PRIVATE, limit
from app.api.v1.stories import scope
from app.auth.dependencies import get_principal
from app.auth.principal import Principal
from app.authz.catalog import PermissionKey as P
from app.authz.service import OrganizationAccess, load_organization_access, require
from app.core.errors import ConflictError, NotFoundError
from app.db.session import get_db_session
from app.models.publishing import (
    Comment,
    ContentEntitlement,
    ContentReport,
    CreatorProfile,
    Follow,
    Publication,
    PublicationChapter,
    PublicationSeries,
    PublicationVersion,
    Reaction,
    ReaderProfile,
    ReadingEvent,
)
from app.models.universe import Universe
from app.models.workspace import WorkspaceMembership
from app.motion.compose import asset_ids, duration
from app.motion.render import RenderError, export_audio
from app.motion.service import media
from app.publishing import files
from app.publishing import schemas as s
from app.publishing import service as svc
from app.schemas.common import API_ERROR_RESPONSES
from app.services.audit_service import record_event
from app.sound import service as sound
from app.stories.service import Desk

desk_router = APIRouter(
    prefix="/universes/{universe_id}/publications",
    tags=["publishing"],
    responses=API_ERROR_RESPONSES,
)
studio_router = APIRouter(
    prefix="/organizations/{organization_id}/publishing",
    tags=["publishing"],
    responses=API_ERROR_RESPONSES,
)


def access(d: Desk = Depends(scope)) -> Desk:
    d.require(P.ASSETS_READ)
    return d


def audit(d: Desk, p: Publication, action: str, **metadata: object) -> None:
    record_event(
        d.db,
        organization_id=p.organization_id,
        workspace_id=d.universe.workspace_id,
        actor_user_id=d.actor,
        action=f"publication.{action}",
        target_type="publication",
        target_id=p.id,
        metadata=metadata,
    )


@desk_router.get("")
async def publications(d: Desk = Depends(access)) -> list[s.PublicationCard]:
    rows = await d.db.scalars(
        select(Publication)
        .where(Publication.universe_id == d.universe.id)
        .order_by(Publication.updated_at.desc())
    )
    return await svc.cards(d.db, list(rows))


@desk_router.post("", status_code=201)
async def create(
    payload: s.PublicationInput, d: Desk = Depends(access)
) -> s.PublicationCard:
    return (await svc.cards(d.db, [await svc.create(d, payload)]))[0]


@desk_router.get("/series")
async def list_series(d: Desk = Depends(access)) -> list[s.SeriesRead]:
    rows = await d.db.scalars(
        select(PublicationSeries)
        .where(PublicationSeries.universe_id == d.universe.id)
        .order_by(PublicationSeries.title)
    )
    return [s.SeriesRead.model_validate(x, from_attributes=True) for x in rows]


@desk_router.post("/series", status_code=201)
async def add_series(payload: s.SeriesInput, d: Desk = Depends(access)) -> s.SeriesRead:
    d.require(P.CONTENT_EDIT)
    row = PublicationSeries(
        organization_id=d.universe.organization_id,
        universe_id=d.universe.id,
        author_id=d.actor,
        **payload.model_dump(),
    )
    d.db.add(row)
    await d.db.commit()
    return s.SeriesRead.model_validate(row, from_attributes=True)


@desk_router.put("/series/{key}", status_code=204)
async def edit_series(
    key: UUID, payload: s.SeriesInput, d: Desk = Depends(access)
) -> None:
    d.require(P.CONTENT_APPROVE)
    row = await d.db.scalar(
        select(PublicationSeries).where(
            PublicationSeries.id == key, PublicationSeries.universe_id == d.universe.id
        )
    )
    if not row:
        raise NotFoundError()
    row.title, row.description = payload.title, payload.description
    await d.db.commit()


@desk_router.get("/{pid}")
async def read(pid: UUID, d: Desk = Depends(access)) -> s.PublicationRead:
    return await svc.read(d, await svc.publication(d, pid))


@desk_router.put("/{pid}", status_code=204)
async def edit(
    pid: UUID, payload: s.PublicationEdit, d: Desk = Depends(access)
) -> None:
    p = await svc.publication(d, pid, payload.version, lock=True)
    if p.status == "published":
        audit(d, p, "updated")
    await svc.edit(d, p, payload)


@desk_router.post("/{pid}/release", status_code=204)
async def release(pid: UUID, payload: s.Release, d: Desk = Depends(access)) -> None:
    p = await svc.publication(d, pid, payload.version, lock=True)
    audit(d, p, payload.action, visibility=payload.visibility)
    await svc.release(d, p, payload)


@desk_router.put("/{pid}/cover", status_code=204)
async def set_cover(
    pid: UUID,
    request: Request,
    asset_id: UUID,
    confirm: bool = False,
    d: Desk = Depends(access),
) -> None:
    p = await svc.publication(d, pid, lock=True)
    d.require(P.CONTENT_APPROVE if p.status == "published" else P.CONTENT_EDIT)
    if p.status == "published" and not confirm:
        raise ConflictError(
            "confirm_live_change", "Readers will see the new cover at once."
        )
    art = (await media(d, {asset_id}))[asset_id]
    storage = request.app.state.storage

    def shrink() -> bytes:
        data = storage.get(art.storage_key)
        svc.read_image(data)
        with Image.open(io.BytesIO(data)) as image:
            small = ImageOps.exif_transpose(image).convert("RGB")
            small.thumbnail((1600, 2400))
            out = io.BytesIO()
            small.save(out, "JPEG", quality=88)
            return out.getvalue()

    key = f"publishing/{p.id}/cover-{uuid4()}.jpg"
    await asyncio.to_thread(
        storage.put, key, await asyncio.to_thread(shrink), "image/jpeg"
    )
    p.cover_key = key
    p.version += 1
    await d.db.commit()


@desk_router.get("/{pid}/cover")
async def cover(pid: UUID, request: Request, d: Desk = Depends(access)) -> Response:
    p = await svc.publication(d, pid)
    if not p.cover_key:
        raise NotFoundError()
    data = await asyncio.to_thread(request.app.state.storage.get, p.cover_key)
    return Response(data, media_type="image/jpeg", headers=PRIVATE)


@desk_router.post("/{pid}/chapters", status_code=201)
async def add_chapter(
    pid: UUID, payload: s.ChapterInput, d: Desk = Depends(access)
) -> UUID:
    row = await svc.add_chapter(d, await svc.publication(d, pid, lock=True), payload)
    await d.db.commit()
    return row.id


@desk_router.put("/{pid}/chapters/order", status_code=204)
async def reorder(pid: UUID, payload: s.Order, d: Desk = Depends(access)) -> None:
    await svc.reorder(d, await svc.publication(d, pid, lock=True), payload.chapters)


@desk_router.post("/{pid}/chapters/from-story", status_code=201)
async def from_story(
    pid: UUID, payload: s.StorySource, d: Desk = Depends(access)
) -> list[UUID]:
    return await svc.from_story(d, await svc.publication(d, pid, lock=True), payload)


@desk_router.put("/{pid}/chapters/{key}", status_code=204)
async def edit_chapter(
    pid: UUID, key: UUID, payload: s.ChapterInput, d: Desk = Depends(access)
) -> None:
    row = await svc.chapter(d, await svc.publication(d, pid), key)
    await svc.edit_chapter(d, row, payload)


@desk_router.delete("/{pid}/chapters/{key}", status_code=204)
async def delete_chapter(
    pid: UUID, key: UUID, request: Request, d: Desk = Depends(access)
) -> None:
    d.require(P.CONTENT_EDIT)
    row = await svc.chapter(d, await svc.publication(d, pid), key)
    if row.live_id:
        raise ConflictError(
            "chapter_released", "Unpublish this chapter instead. It has been released."
        )
    keys = svc.stored(
        list(
            await d.db.scalars(
                select(PublicationVersion.content).where(
                    PublicationVersion.chapter_id == row.id
                )
            )
        )
    )
    await d.db.delete(row)
    await d.db.commit()
    storage = request.app.state.storage
    await asyncio.to_thread(lambda: [storage.delete(k) for k in keys])


@desk_router.post("/{pid}/chapters/{key}/release", status_code=204)
async def release_chapter(
    pid: UUID, key: UUID, payload: s.ChapterRelease, d: Desk = Depends(access)
) -> None:
    p = await svc.publication(d, pid, lock=True)
    row = await svc.chapter(d, p, key)
    audit(d, p, f"chapter_{payload.action}", chapter=str(key))
    await svc.release_chapter(d, row, payload)


@desk_router.post("/{pid}/chapters/{key}/pages", status_code=201)
async def start_pages(
    pid: UUID, key: UUID, payload: s.PagesSource, d: Desk = Depends(access)
) -> UUID:
    row = await svc.chapter(d, await svc.publication(d, pid), key)
    return await svc.start_pages(d, row, payload)


@desk_router.put("/{pid}/chapters/{key}/versions/{vid}/pages/{index}", status_code=204)
async def put_page(
    pid: UUID,
    key: UUID,
    vid: UUID,
    index: int,
    request: Request,
    d: Desk = Depends(access),
) -> None:
    data = bytearray()
    async for part in request.stream():
        data += part
        if len(data) > svc.PAGE_BYTES:
            raise svc.invalid("Pages can be up to 10 MiB each")
    row = await svc.chapter(d, await svc.publication(d, pid), key)
    await svc.put_page(d, row, vid, index, bytes(data), request.app.state.storage)


@desk_router.post("/{pid}/chapters/{key}/video", status_code=201)
async def add_video(
    pid: UUID,
    key: UUID,
    payload: s.VideoSource,
    request: Request,
    d: Desk = Depends(access),
) -> UUID:
    row = await svc.chapter(d, await svc.publication(d, pid), key)
    return await svc.from_render(d, row, payload, request.app.state.storage)


async def exporting[T](request: Request, work: Callable[[], T]) -> T:
    busy: asyncio.Semaphore = request.app.state.publication_exports
    if busy.locked():
        raise ConflictError("export_busy", "Another export is running. Try again soon.")
    async with busy:
        return await asyncio.to_thread(work)


@desk_router.post("/{pid}/chapters/{key}/versions/{vid}/audio", status_code=201)
async def add_audio(
    pid: UUID,
    key: UUID,
    vid: UUID,
    payload: s.AudioSource,
    request: Request,
    d: Desk = Depends(access),
) -> UUID:
    d.require(P.CONTENT_EDIT)
    await svc.chapter(d, await svc.publication(d, pid), key)
    scene = await sound.project(d, payload.audio_id)
    reel = sound.reel_of(scene, await sound.read(d, scene))
    if not duration(reel):
        raise svc.invalid("Add audio to that sound project's timeline first")
    found = await media(d, asset_ids(reel))
    if sum(a.size_bytes for a in found.values()) > EXPORT_BYTES:
        raise svc.invalid("That sound project uses more than 300 MiB of files")
    await limit(request, d, 1, "publication_export", 60)
    sources = {k: a.storage_key for k, a in found.items()}
    await d.db.commit()
    storage = request.app.state.storage

    def work() -> bytes:
        with tempfile.TemporaryDirectory() as box:
            paths = {k: Path(box) / str(k) for k in sources}
            for k, name in sources.items():
                paths[k].write_bytes(storage.get(name))
            target = Path(box) / "chapter.mp3"
            export_audio(reel, paths, target)
            return target.read_bytes()

    try:
        data = await exporting(request, work)
    except (RenderError, OSError, subprocess.SubprocessError) as exc:
        raise svc.invalid("That sound project could not be mixed") from exc
    row = await svc.chapter(d, await svc.publication(d, pid), key)
    return await svc.score(d, row, vid, payload.audio_id, data, storage)


@desk_router.get("/{pid}/export")
async def export(
    pid: UUID,
    request: Request,
    kind: Literal["epub", "pdf", "cbz", "zip", "mp4", "mp3"],
    chapter_id: UUID | None = None,
    d: Desk = Depends(access),
) -> Response:
    """Download released chapters, or the newest version of any never released."""
    p = await svc.publication(d, pid)
    rows = [c for c in await svc.ordered(d.db, pid) if chapter_id in (None, c.id)]
    newest = {
        v.chapter_id: v
        for v in await d.db.scalars(
            select(PublicationVersion)
            .where(
                PublicationVersion.chapter_id.in_([c.id for c in rows]),
                PublicationVersion.status == "ready",
            )
            .order_by(PublicationVersion.version)
        )
    }
    held = [
        (c, await svc.version(d.db, c, c.live_id) if c.live_id else newest.get(c.id))
        for c in rows
    ]
    work = files.Work(
        id=p.id,
        title=p.title,
        author=p.author,
        language=p.language,
        description=p.description,
        cover_key=p.cover_key,
        direction=p.direction,
        chapters=[(c.title, v.content) for c, v in held if v],
    )
    await limit(request, d, 1, "publication_export", 60)
    await d.db.commit()
    storage = request.app.state.storage
    if kind in ("mp4", "mp3"):
        clip = next(
            (
                v.content if kind == "mp4" else v.content["audio"]
                for _, v in held
                if v and (v.kind == "video" if kind == "mp4" else "audio" in v.content)
            ),
            None,
        )
        if not chapter_id or not clip:
            raise svc.invalid(f"Choose a chapter that has {kind.upper()} content")
        data = await asyncio.to_thread(storage.get, clip["key"])
    else:
        make: dict[str, Callable[[], bytes]] = {
            "epub": lambda: files.epub(work, storage),
            "pdf": lambda: files.pdf(work, storage),
            "cbz": lambda: files.images(work, storage, True),
            "zip": lambda: files.images(work, storage, False),
        }
        data = await exporting(request, make[kind])
    types = {
        "epub": files.MIME,
        "pdf": "application/pdf",
        "cbz": "application/vnd.comicbook+zip",
        "zip": "application/zip",
        "mp4": "video/mp4",
        "mp3": "audio/mpeg",
    }
    name = p.slug.rsplit("-", 1)[0]
    return Response(
        data,
        media_type=types[kind],
        headers={
            **PRIVATE,
            "Content-Disposition": f'attachment; filename="{name}.{kind}"',
        },
    )


@desk_router.post("/{pid}/invites", status_code=201)
async def invite(
    pid: UUID, payload: s.Invite, d: Desk = Depends(access)
) -> s.InviteRead:
    d.require(P.CONTENT_APPROVE)
    p = await svc.publication(d, pid, lock=True)
    email = payload.email.lower()
    row = await d.db.scalar(
        select(ContentEntitlement).where(
            ContentEntitlement.publication_id == p.id, ContentEntitlement.email == email
        )
    )
    if row:
        row.source = payload.source
    else:
        row = ContentEntitlement(
            publication_id=p.id, author_id=d.actor, email=email, source=payload.source
        )
        d.db.add(row)
    await d.db.commit()
    return s.InviteRead.model_validate(row, from_attributes=True)


@desk_router.delete("/{pid}/invites/{key}", status_code=204)
async def uninvite(pid: UUID, key: UUID, d: Desk = Depends(access)) -> None:
    d.require(P.CONTENT_APPROVE)
    p = await svc.publication(d, pid)
    row = await d.db.get(ContentEntitlement, key)
    if not row or row.publication_id != p.id:
        raise NotFoundError()
    await d.db.delete(row)
    await d.db.commit()


@dataclass(frozen=True, slots=True)
class Studio:
    """An organization's publishing, limited to workspaces the member can open."""

    access: OrganizationAccess
    user_id: UUID

    @property
    def id(self) -> UUID:
        return self.access.organization.id

    def mine(self) -> ColumnElement[bool]:
        inside = Publication.organization_id == self.id
        if P.WORKSPACES_MANAGE.value in self.access.permissions:
            return inside
        return and_(
            inside,
            Publication.universe_id.in_(
                select(Universe.id)
                .join(
                    WorkspaceMembership,
                    WorkspaceMembership.workspace_id == Universe.workspace_id,
                )
                .where(WorkspaceMembership.user_id == self.user_id)
            ),
        )


async def studio(
    organization_id: UUID,
    principal: Principal = Depends(get_principal),
    db: AsyncSession = Depends(get_db_session),
) -> Studio:
    found = await load_organization_access(db, principal, organization_id)
    require(found, P.UNIVERSES_READ)
    return Studio(found, principal.user_id)


async def follower_count(db: AsyncSession, oid: UUID) -> int:
    return (
        await db.scalar(
            select(func.count())
            .select_from(Follow)
            .where(Follow.organization_id == oid)
        )
        or 0
    )


@studio_router.get("")
async def overview(
    a: Studio = Depends(studio), db: AsyncSession = Depends(get_db_session)
) -> s.Overview:
    oid = a.id
    rows = await db.scalars(
        select(Publication).where(a.mine()).order_by(Publication.updated_at.desc())
    )
    profile = await db.get(CreatorProfile, oid)
    return s.Overview(
        publications=await svc.cards(db, list(rows)),
        profile=s.CreatorInput.model_validate(profile, from_attributes=True)
        if profile
        else None,
        followers=await follower_count(db, oid),
        open_reports=await db.scalar(
            select(func.count())
            .select_from(ContentReport)
            .join(Publication, Publication.id == ContentReport.publication_id)
            .where(a.mine(), ContentReport.status == "open")
        )
        or 0,
    )


@studio_router.put("/profile", status_code=204)
async def save_profile(
    payload: s.CreatorInput,
    a: Studio = Depends(studio),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    require(a.access, P.CONTENT_APPROVE)
    row = await db.get(CreatorProfile, a.id)
    if row:
        for key, value in payload.model_dump().items():
            setattr(row, key, value)
    else:
        db.add(CreatorProfile(organization_id=a.id, **payload.model_dump()))
    try:
        await db.commit()
    except IntegrityError as exc:
        raise ConflictError("handle_taken", "That address is taken") from exc


def comment_read(c: Comment, name: str | None, mine: bool = False) -> s.CommentRead:
    return s.CommentRead(
        id=c.id,
        publication_id=c.publication_id,
        chapter_id=c.chapter_id,
        name=name or "Reader",
        body=c.body,
        mine=mine,
        hidden=c.hidden_at is not None,
        created_at=c.created_at,
    )


@studio_router.get("/reports")
async def reports(
    a: Studio = Depends(studio), db: AsyncSession = Depends(get_db_session)
) -> list[s.ReaderReport]:
    require(a.access, P.CONTENT_REVIEW)
    rows = await db.execute(
        select(ContentReport, Publication.title, Comment, ReaderProfile.name)
        .join(Publication, Publication.id == ContentReport.publication_id)
        .outerjoin(Comment, Comment.id == ContentReport.comment_id)
        .outerjoin(ReaderProfile, ReaderProfile.user_id == Comment.user_id)
        .where(
            a.mine(),
            ContentReport.status == "open",
        )
        .order_by(ContentReport.created_at)
        .limit(200)
    )
    return [
        s.ReaderReport(
            id=r.id,
            publication=title,
            reason=r.reason,
            detail=r.detail,
            comment=comment_read(c, name) if c else None,
            created_at=r.created_at,
        )
        for r, title, c, name in rows.all()
    ]


@studio_router.get("/comments")
async def comments(
    a: Studio = Depends(studio), db: AsyncSession = Depends(get_db_session)
) -> list[s.CommentRead]:
    require(a.access, P.CONTENT_REVIEW)
    rows = await db.execute(
        select(Comment, ReaderProfile.name)
        .join(Publication, Publication.id == Comment.publication_id)
        .outerjoin(ReaderProfile, ReaderProfile.user_id == Comment.user_id)
        .where(a.mine())
        .order_by(Comment.created_at.desc())
        .limit(200)
    )
    return [comment_read(c, name) for c, name in rows.all()]


@studio_router.post("/comments/{key}", status_code=204)
async def moderate_comment(
    key: UUID,
    action: Literal["hide", "restore"],
    a: Studio = Depends(studio),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    require(a.access, P.CONTENT_REVIEW)
    row = await db.scalar(
        select(Comment)
        .join(Publication, Publication.id == Comment.publication_id)
        .where(Comment.id == key, a.mine())
    )
    if not row:
        raise NotFoundError()
    row.hidden_at = datetime.now(UTC) if action == "hide" else None
    await db.commit()


@studio_router.post("/reports/{key}/resolve", status_code=204)
async def resolve_report(
    key: UUID,
    a: Studio = Depends(studio),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    require(a.access, P.CONTENT_REVIEW)
    row = await db.scalar(
        select(ContentReport)
        .join(Publication, Publication.id == ContentReport.publication_id)
        .where(ContentReport.id == key, a.mine())
    )
    if not row:
        raise NotFoundError()
    row.status = "resolved"
    await db.commit()


@studio_router.get("/analytics")
async def analytics(
    days: int = Query(default=30, ge=1, le=365),
    a: Studio = Depends(studio),
    db: AsyncSession = Depends(get_db_session),
) -> s.Analytics:
    """Counts of recorded reading only. Nothing here is estimated."""
    oid = a.id
    today = datetime.now(UTC).date()
    since = today - timedelta(days=days - 1)
    views = func.count(case((ReadingEvent.kind == "view", 1)))
    readers = func.count(ReadingEvent.reader.distinct())
    completed = func.count(
        case((ReadingEvent.kind == "complete", ReadingEvent.reader)).distinct()
    )
    mine = (a.mine(), ReadingEvent.day >= since)
    base = select(ReadingEvent).join(
        Publication, Publication.id == ReadingEvent.publication_id
    )
    daily: dict[date, tuple[int, int]] = {
        day: (v, r)
        for day, v, r in (
            await db.execute(
                base.with_only_columns(ReadingEvent.day, views, readers)
                .where(*mine)
                .group_by(ReadingEvent.day)
            )
        ).all()
    }
    joined = cast(func.timezone("UTC", Follow.created_at), Date)
    follows: dict[date, int] = {
        day: n
        for day, n in (
            await db.execute(
                select(joined, func.count())
                .where(Follow.organization_id == oid, joined >= since)
                .group_by(joined)
            )
        ).all()
    }
    by_work = {
        k: (v, r, c)
        for k, v, r, c in (
            await db.execute(
                base.with_only_columns(
                    ReadingEvent.publication_id, views, readers, completed
                )
                .where(*mine)
                .group_by(ReadingEvent.publication_id)
            )
        ).all()
    }
    by_chapter = {
        k: (v, r, c)
        for k, v, r, c in (
            await db.execute(
                base.with_only_columns(
                    ReadingEvent.chapter_id, views, readers, completed
                )
                .where(*mine)
                .group_by(ReadingEvent.chapter_id)
            )
        ).all()
    }

    start = datetime.combine(since, datetime.min.time(), UTC)

    async def tally(table: type[Reaction] | type[Comment]) -> dict[UUID, int]:
        rows = await db.execute(
            select(table.publication_id, func.count())
            .join(Publication, Publication.id == table.publication_id)
            .where(a.mine(), table.created_at >= start)
            .group_by(table.publication_id)
        )
        return {k: n for k, n in rows.all()}

    likes, notes = await tally(Reaction), await tally(Comment)
    works = list(
        await db.scalars(
            select(Publication)
            .where(
                a.mine(),
                or_(
                    Publication.status != "draft",
                    exists().where(
                        PublicationChapter.publication_id == Publication.id,
                        PublicationChapter.live_id.is_not(None),
                    ),
                ),
            )
            .order_by(Publication.title)
        )
    )
    chapters: dict[UUID, list[s.ChapterStats]] = {}
    for c in await db.scalars(
        select(PublicationChapter)
        .where(
            PublicationChapter.publication_id.in_([p.id for p in works]),
            PublicationChapter.live_id.is_not(None),
        )
        .order_by(PublicationChapter.position)
    ):
        v, r, done = by_chapter.get(c.id, (0, 0, 0))
        chapters.setdefault(c.publication_id, []).append(
            s.ChapterStats(id=c.id, title=c.title, views=v, readers=r, completed=done)
        )
    result = []
    for p in works:
        v, r, done = by_work.get(p.id, (0, 0, 0))
        result.append(
            s.WorkStats(
                id=p.id,
                title=p.title,
                views=v,
                readers=r,
                completed=done,
                likes=likes.get(p.id, 0),
                comments=notes.get(p.id, 0),
                chapters=chapters.get(p.id, []),
            )
        )
    return s.Analytics(
        days=[
            s.DayCount(
                day=day.isoformat(),
                views=daily.get(day, (0, 0))[0],
                readers=daily.get(day, (0, 0))[1],
                followers=follows.get(day, 0),
            )
            for day in (since + timedelta(days=i) for i in range(days))
        ],
        works=sorted(result, key=lambda w: -w.views),
        followers=await follower_count(db, oid),
    )
