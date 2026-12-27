"""Packaging and releasing work. Every version is a frozen copy of its source."""

import asyncio
import io
import re
import secrets
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.catalog import PermissionKey as P
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models.animation import RenderJob
from app.models.publishing import (
    ContentEntitlement,
    CreatorProfile,
    Publication,
    PublicationChapter,
    PublicationSeries,
    PublicationVersion,
)
from app.motion import service as motion
from app.publishing import schemas as s
from app.storage.base import AssetStorage
from app.stories.intelligence import reading_order
from app.stories.service import Desk
from app.visual import service as visual

PAGE_BYTES = 10 * 1024 * 1024
MAX_CHAPTERS = 2000
TOKEN = "abcdefghijkmnpqrstuvwxyz23456789"


def invalid(reason: str) -> AppError:
    return AppError("invalid_publication", reason, 422)


def make_slug(title: str) -> str:
    stem = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:50].strip("-")
    token = "".join(secrets.choice(TOKEN) for _ in range(12))
    return f"{stem or 'story'}-{token}"


async def publication(
    d: Desk, pid: UUID, expected: int | None = None, *, lock: bool = False
) -> Publication:
    q = select(Publication).where(
        Publication.id == pid, Publication.universe_id == d.universe.id
    )
    p = await d.db.scalar(q.with_for_update(key_share=True) if lock else q)
    if not p:
        raise NotFoundError()
    if expected is not None and p.version != expected:
        raise ConflictError(
            "stale_version", "Someone changed this publication. Reload to see it."
        )
    return p


async def chapter(d: Desk, p: Publication, key: UUID) -> PublicationChapter:
    row = await d.db.scalar(
        select(PublicationChapter)
        .where(PublicationChapter.id == key, PublicationChapter.publication_id == p.id)
        .with_for_update()
    )
    if not row:
        raise NotFoundError()
    return row


async def version(
    db: AsyncSession, row: PublicationChapter, key: UUID | None
) -> PublicationVersion:
    v = await db.scalar(
        select(PublicationVersion).where(
            PublicationVersion.chapter_id == row.id, PublicationVersion.id == key
        )
    )
    if not v:
        raise NotFoundError()
    return v


async def cards(db: AsyncSession, rows: list[Publication]) -> list[s.PublicationCard]:
    counted = await db.execute(
        select(PublicationChapter.publication_id, func.count())
        .where(PublicationChapter.publication_id.in_([p.id for p in rows]))
        .group_by(PublicationChapter.publication_id)
    )
    counts = {key: n for key, n in counted.all()}
    return [
        s.PublicationCard(
            **{
                k: getattr(p, k)
                for k in (
                    "id", "universe_id", "slug", "version", "kind", "title", "status",
                    "visibility", "release_at", "updated_at",
                )
            },
            has_cover=p.cover_key is not None,
            blocked=p.blocked_at is not None,
            chapters=counts.get(p.id, 0),
        )
        for p in rows
    ]  # fmt: skip


async def check_series(d: Desk, key: UUID | None) -> None:
    if key and not await d.db.scalar(
        select(PublicationSeries.id).where(
            PublicationSeries.id == key, PublicationSeries.universe_id == d.universe.id
        )
    ):
        raise invalid("Choose a series from this universe")


async def create(d: Desk, r: s.PublicationInput) -> Publication:
    d.require(P.CONTENT_CREATE)
    await check_series(d, r.series_id)
    p = Publication(
        organization_id=d.universe.organization_id,
        universe_id=d.universe.id,
        author_id=d.actor,
        slug=make_slug(r.title),
        **r.model_dump(),
    )
    d.db.add(p)
    await d.db.commit()
    return p


async def edit(d: Desk, p: Publication, r: s.PublicationEdit) -> None:
    d.require(P.CONTENT_APPROVE if p.status == "published" else P.CONTENT_EDIT)
    if p.status == "published" and not r.confirm:
        raise ConflictError(
            "confirm_live_change",
            "Readers will see these changes at once. Confirm first.",
        )
    await check_series(d, r.series_id)
    for key, value in r.model_dump(exclude={"version", "confirm"}).items():
        setattr(p, key, value)
    p.version += 1
    await d.db.commit()


async def release(d: Desk, p: Publication, r: s.Release) -> None:
    d.require(P.CONTENT_APPROVE)
    if r.action == "publish":
        ready = await d.db.scalar(
            select(PublicationChapter.id)
            .where(
                PublicationChapter.publication_id == p.id,
                PublicationChapter.status == "published",
                PublicationChapter.live_id.is_not(None),
            )
            .limit(1)
        )
        if not ready:
            raise invalid("Publish at least one chapter first")
        if r.visibility != "private" and not await d.db.get(
            CreatorProfile, p.organization_id
        ):
            raise invalid("Set up your creator profile before releasing work")
        p.status = "published"
        p.visibility, p.access = r.visibility, r.access
        p.release_at = (
            r.release_at
            or (
                p.release_at
                if p.release_at and p.release_at <= datetime.now(UTC)
                else None
            )
            or datetime.now(UTC)
        )
    else:
        p.status = "archived" if r.action == "archive" else "draft"
    p.version += 1
    await d.db.commit()


async def ordered(db: AsyncSession, pid: UUID) -> list[PublicationChapter]:
    return list(
        await db.scalars(
            select(PublicationChapter)
            .where(PublicationChapter.publication_id == pid)
            .order_by(PublicationChapter.position, PublicationChapter.id)
        )
    )


async def add_chapter(d: Desk, p: Publication, r: s.ChapterInput) -> PublicationChapter:
    d.require(P.CONTENT_EDIT)
    held = await ordered(d.db, p.id)
    if len(held) >= MAX_CHAPTERS:
        raise invalid(f"A publication holds up to {MAX_CHAPTERS} chapters")
    row = PublicationChapter(
        publication_id=p.id,
        author_id=d.actor,
        position=held[-1].position + 1 if held else 0,
        **(r.model_dump() | {"number": r.number or str(len(held) + 1)}),
    )
    d.db.add(row)
    await d.db.flush()
    return row


async def edit_chapter(d: Desk, row: PublicationChapter, r: s.ChapterInput) -> None:
    d.require(P.CONTENT_APPROVE if row.status == "published" else P.CONTENT_EDIT)
    for key, value in r.model_dump().items():
        setattr(row, key, value)
    await d.db.commit()


async def reorder(d: Desk, p: Publication, ids: list[UUID]) -> None:
    d.require(P.CONTENT_APPROVE if p.status == "published" else P.CONTENT_EDIT)
    rows = {c.id: c for c in await ordered(d.db, p.id)}
    if len(ids) != len(set(ids)) or set(ids) != rows.keys():
        raise ConflictError(
            "stale_order", "The chapters changed. Reload and try again."
        )
    for i, key in enumerate(ids):
        rows[key].position = i
    await d.db.commit()


async def release_chapter(
    d: Desk, row: PublicationChapter, r: s.ChapterRelease
) -> None:
    d.require(P.CONTENT_APPROVE)
    if r.action == "unpublish":
        row.status = "draft"
    else:
        v = await version(d.db, row, r.version_id or row.live_id)
        if v.status != "ready":
            raise invalid("This version is still being packaged")
        if row.live_id and row.live_id != v.id and not r.replace:
            raise ConflictError(
                "confirm_replace",
                f"Version {v.version} will replace what readers see now. Confirm first.",
            )
        row.live_id, row.status, row.access = v.id, "published", r.access
        row.release_at = r.release_at or (
            row.release_at
            if row.release_at and row.release_at <= datetime.now(UTC)
            else datetime.now(UTC)
        )
    await d.db.commit()


async def new_version(
    d: Desk,
    row: PublicationChapter,
    kind: str,
    note: str,
    content: dict[str, Any],
    status: str = "ready",
    **source: UUID | None,
) -> PublicationVersion:
    d.require(P.CONTENT_EDIT)
    last = await d.db.scalar(
        select(func.max(PublicationVersion.version)).where(
            PublicationVersion.chapter_id == row.id
        )
    )
    v = PublicationVersion(
        id=uuid4(),
        chapter_id=row.id,
        author_id=d.actor,
        version=(last or 0) + 1,
        status=status,
        kind=kind,
        note=note,
        content=content,
        **source,
    )
    d.db.add(v)
    await d.db.flush()
    return v


def blocks(body: str) -> list[dict[str, str]]:
    found = []
    for part in re.split(r"\n\s*\n", body.replace("\r\n", "\n").strip()):
        text = part.strip()
        if not text:
            continue
        if re.fullmatch(r"(\*\s*){3,}|-{3,}|#", text):
            found.append({"kind": "break", "text": ""})
        else:
            found.append({"kind": "text", "text": text})
    return found


async def from_story(d: Desk, p: Publication, r: s.StorySource) -> list[UUID]:
    """Freeze story sections, each with the scenes inside it, as chapters."""
    d.require(P.CONTENT_EDIT)
    if r.chapter_id and len(r.sections) != 1:
        raise invalid("Choose one story section for this chapter")
    await d.story(r.story_id)
    _, head = await d.head(r.story_id, None)
    sections = reading_order(await d.read(r.story_id, head))
    known = {x.id: x for x in sections if x.kind in ("chapter", "scene")}
    if not set(r.sections) <= known.keys():
        raise invalid("Choose chapters or scenes from the official manuscript")
    made = []
    for key in r.sections:
        inside = {key}
        content: list[dict[str, str]] = []
        for x in sections:
            if x.id != key and x.parent_id not in inside:
                continue
            inside.add(x.id)
            if x.id not in known:
                continue
            text = blocks(x.body) + blocks(x.dialogue)
            if x.id != key and text and content:
                content.append({"kind": "break", "text": ""})
            content += text
        if not content:
            raise invalid(f"“{known[key].title}” has no text to publish")
        row = (
            await chapter(d, p, r.chapter_id)
            if r.chapter_id
            else await add_chapter(d, p, s.ChapterInput(title=known[key].title[:160]))
        )
        await new_version(
            d, row, "text", r.note, {"blocks": content}, story_id=r.story_id
        )
        made.append(row.id)
    await d.db.commit()
    return made


def stored(contents: list[dict[str, Any]]) -> set[str]:
    """Every file these versions keep. Versions of one chapter may share files."""
    found = set()
    for body in contents:
        for part in [body, body.get("audio"), *(body.get("pages") or [])]:
            if part and "key" in part:
                found.add(part["key"])
    return found


def folder(v: PublicationVersion) -> str:
    return f"publishing/{v.chapter_id}/{v.id}"


async def start_pages(d: Desk, row: PublicationChapter, r: s.PagesSource) -> UUID:
    if r.visual_id:
        await visual.project(d, r.visual_id)
    v = await new_version(
        d,
        row,
        "pages",
        r.note,
        {"vertical": r.vertical, "pages": [None] * r.count},
        "building",
        visual_id=r.visual_id,
    )
    await d.db.commit()
    return v.id


def read_image(data: bytes, limit: int = 40_000_000) -> tuple[str, int, int]:
    try:
        with Image.open(io.BytesIO(data)) as art:
            if (
                art.format not in ("JPEG", "PNG", "WEBP")
                or art.width * art.height > limit
            ):
                raise invalid("Pages must be JPEG, PNG or WebP, up to 40 megapixels")
            art.load()
            return art.format.lower(), art.width, art.height
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise invalid("That page is not a readable image") from exc


async def put_page(
    d: Desk,
    row: PublicationChapter,
    key: UUID,
    index: int,
    data: bytes,
    storage: AssetStorage,
) -> None:
    d.require(P.CONTENT_EDIT)
    v = await version(d.db, row, key)
    pages = list(v.content.get("pages") or [])
    if v.status != "building" or not 0 <= index < len(pages):
        raise ConflictError(message="This version is not accepting pages")
    if not data or len(data) > PAGE_BYTES:
        raise invalid("Pages can be up to 10 MiB each")
    kind, width, height = await asyncio.to_thread(read_image, data)
    name = f"{folder(v)}/{index:04d}.{kind}"
    await asyncio.to_thread(storage.put, name, data, f"image/{kind}")
    pages[index] = {
        "key": name,
        "type": f"image/{kind}",
        "width": width,
        "height": height,
        "size": len(data),
    }
    v.content = v.content | {"pages": pages}
    if all(pages):
        v.status = "ready"
    await d.db.commit()


async def from_render(
    d: Desk, row: PublicationChapter, r: s.VideoSource, storage: AssetStorage
) -> UUID:
    await motion.project(d, r.animation_id)
    job = await d.db.scalar(
        select(RenderJob).where(
            RenderJob.id == r.render_id, RenderJob.project_id == r.animation_id
        )
    )
    if (
        not job
        or job.status != "done"
        or not job.storage_key
        or job.settings.get("kind") == "gif"
    ):
        raise invalid("Choose a finished MP4 render")
    v = await new_version(d, row, "video", r.note, {}, animation_id=r.animation_id)
    data = await asyncio.to_thread(storage.get, job.storage_key)
    name = f"{folder(v)}/video.mp4"
    await asyncio.to_thread(storage.put, name, data, "video/mp4")
    v.content = {"key": name, "size": len(data)}
    await d.db.commit()
    return v.id


async def read(d: Desk, p: Publication) -> s.PublicationRead:
    rows = await ordered(d.db, p.id)
    found: dict[UUID, list[s.ReleaseVersion]] = {}
    for v in await d.db.scalars(
        select(PublicationVersion)
        .where(PublicationVersion.chapter_id.in_([c.id for c in rows]))
        .order_by(PublicationVersion.version.desc())
    ):
        found.setdefault(v.chapter_id, []).append(
            s.ReleaseVersion(
                **{
                    k: getattr(v, k)
                    for k in (
                        "id", "version", "status", "kind", "note", "story_id",
                        "visual_id", "animation_id", "audio_id", "created_at",
                    )
                },
                pages=len(v.content.get("pages") or []),
                words=sum(
                    len(b["text"].split()) for b in v.content.get("blocks") or []
                ),
                audio="audio" in v.content,
            )
        )  # fmt: skip
    invites = await d.db.scalars(
        select(ContentEntitlement)
        .where(ContentEntitlement.publication_id == p.id)
        .order_by(ContentEntitlement.email)
    )
    series = await d.db.scalars(
        select(PublicationSeries)
        .where(PublicationSeries.universe_id == d.universe.id)
        .order_by(PublicationSeries.title)
    )
    fields = s.PublicationInput.model_fields
    return s.PublicationRead(
        **{k: getattr(p, k) for k in fields},
        access=p.access,
        card=(await cards(d.db, [p]))[0],
        chapters=[
            s.ChapterRead(
                **{
                    k: getattr(c, k)
                    for k in s.ChapterRead.model_fields
                    if k != "versions"
                },
                versions=found.get(c.id, []),
            )
            for c in rows
        ],
        invites=[s.InviteRead.model_validate(i, from_attributes=True) for i in invites],
        series=[s.SeriesRead.model_validate(x, from_attributes=True) for x in series],
    )


async def score(
    d: Desk,
    row: PublicationChapter,
    key: UUID,
    audio_id: UUID,
    data: bytes,
    storage: AssetStorage,
) -> UUID:
    """A new version of a chapter with sound. The original stays as it was."""
    base = await version(d.db, row, key)
    if base.status != "ready" or base.kind == "video":
        raise invalid("Add audio to a finished text or page version")
    v = await new_version(
        d,
        row,
        base.kind,
        base.note,
        base.content,
        story_id=base.story_id,
        visual_id=base.visual_id,
        audio_id=audio_id,
    )
    name = f"{folder(v)}/audio.mp3"
    await asyncio.to_thread(storage.put, name, data, "audio/mpeg")
    v.content = base.content | {"audio": {"key": name, "size": len(data)}}
    await d.db.commit()
    return v.id
