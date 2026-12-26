"""Public reading. Anyone may open released work; an account adds a library."""

import asyncio
import hashlib
import re
from collections.abc import Iterable
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal
from app.auth.rate_limit import get_client_ip, rate_limit_key
from app.core.errors import (
    AppError,
    AuthenticationRequiredError,
    ConflictError,
    NotFoundError,
)
from app.db.session import get_db_session
from app.models.organization import Organization
from app.models.publishing import (
    Bookmark,
    Comment,
    ContentReport,
    CreatorProfile,
    Follow,
    Publication,
    PublicationChapter,
    Reaction,
    ReaderProfile,
    ReadingEvent,
    ReadingProgress,
)
from app.publishing import reading as svc
from app.publishing import schemas as s
from app.publishing.reading import Reader
from app.schemas.common import API_ERROR_RESPONSES

router = APIRouter(prefix="/reading", tags=["reading"], responses=API_ERROR_RESPONSES)
SPAN = 4 * 1024 * 1024
# Browsers may keep files but must ask again, so withdrawn access takes effect.
MEDIA = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-cache"}


async def image(request: Request, key: str, kind: str) -> Response:
    """Stored keys are never reused, so the key identifies the bytes."""
    tag = f'"{hashlib.sha256(key.encode()).hexdigest()[:32]}"'
    head = {**MEDIA, "ETag": tag}
    if request.headers.get("If-None-Match") == tag:
        return Response(status_code=304, headers=head)
    data = await asyncio.to_thread(request.app.state.storage.get, key)
    return Response(data, media_type=kind, headers=head)


async def reader(
    request: Request,
    x_narrato_reader: str = Header(default="", max_length=80),
    db: AsyncSession = Depends(get_db_session),
) -> Reader:
    try:
        who = await get_principal(request, db)
    except AuthenticationRequiredError:
        who = None
    return Reader(db, who, x_narrato_reader)


async def member(r: Reader = Depends(reader)) -> Reader:
    await r.ensure_profile()
    return r


async def limit(request: Request, name: str, key: str, ceiling: int) -> bool:
    hit = await request.app.state.rate_limiter.hit(
        rate_limit_key(f"reading_{name}", key), ceiling, 3600
    )
    return bool(hit.allowed)


async def throttle(request: Request, name: str, r: Reader, ceiling: int) -> None:
    if not await limit(request, name, str(r.id), ceiling):
        raise AppError("rate_limited", "Too many at once. Try again later.", 429)


@router.get("/discover")
async def discover(r: Reader = Depends(reader)) -> s.Discover:
    db = r.db
    rule = svc.listed(await r.mature())
    newest = Publication.release_at.desc()
    recent = list(
        await db.scalars(select(Publication).where(rule).order_by(newest).limit(12))
    )
    # The newest pick from each creator, so one studio cannot fill the shelf.
    picks = list(
        await db.scalars(
            select(Publication)
            .where(rule, Publication.featured)
            .ext(distinct_on(Publication.organization_id))
            .order_by(Publication.organization_id, newest)
            .limit(12)
        )
    )
    count = func.count(ReadingEvent.reader.distinct())
    trending = list(
        await db.scalars(
            select(Publication)
            .join(ReadingEvent, ReadingEvent.publication_id == Publication.id)
            .where(rule, ReadingEvent.day > func.current_date() - 7)
            .group_by(Publication.id)
            .order_by(count.desc(), newest)
            .limit(12)
        )
    )
    genres = await db.execute(
        select(Publication.genre, func.count())
        .where(rule, Publication.genre != "")
        .group_by(Publication.genre)
        .order_by(func.count().desc(), Publication.genre)
        .limit(16)
    )
    recommended: list[Publication] = []
    if r.who:
        read = select(ReadingProgress.publication_id).where(
            ReadingProgress.user_id == r.id
        )
        liked = select(Publication.genre).where(
            Publication.id.in_(read), Publication.genre != ""
        )
        recommended = list(
            await db.scalars(
                select(Publication)
                .where(rule, Publication.genre.in_(liked), Publication.id.not_in(read))
                .order_by(newest)
                .limit(12)
            )
        )
    people = await svc.creators(
        db,
        await db.scalars(
            select(Publication.organization_id)
            .where(rule)
            .group_by(Publication.organization_id)
            .order_by(func.max(Publication.release_at).desc())
            .limit(12)
        ),
    )
    return s.Discover(
        recent=await svc.works(db, recent),
        trending=await svc.works(db, trending),
        featured=await svc.works(db, picks),
        recommended=await svc.works(db, recommended),
        genres=[s.Named(name=g, works=n) for g, n in genres.all()],
        creators=list(people.values()),
    )


@router.get("/search")
async def search(
    q: str = "",
    genre: str = "",
    kind: s.Kind | None = None,
    r: Reader = Depends(reader),
) -> list[s.Work]:
    find = select(Publication).where(svc.listed(await r.mature()))
    if words := q.strip()[:100]:
        safe = re.sub(r"([\\%_])", r"\\\1", words)
        find = find.where(
            or_(
                *(
                    x.ilike(f"%{safe}%")
                    for x in (
                        Publication.title,
                        Publication.author,
                        Publication.description,
                    )
                ),
                Publication.tags.contains([words.lower()]),
            )
        )
    if genre:
        find = find.where(func.lower(Publication.genre) == genre.lower())
    if kind:
        find = find.where(Publication.kind == kind)
    rows = await r.db.scalars(find.order_by(Publication.release_at.desc()).limit(60))
    return await svc.works(r.db, rows)


async def creator(db: AsyncSession, handle: str) -> CreatorProfile:
    row = await db.scalar(select(CreatorProfile).where(CreatorProfile.handle == handle))
    if not row:
        raise NotFoundError()
    return row


@router.get("/creators/{handle}")
async def creator_page(handle: str, r: Reader = Depends(reader)) -> s.CreatorPage:
    row = await creator(r.db, handle)
    oid = row.organization_id
    rows = list(
        await r.db.scalars(
            select(Publication)
            .where(svc.listed(await r.mature()), Publication.organization_id == oid)
            .order_by(Publication.featured.desc(), Publication.release_at.desc())
        )
    )
    following = bool(
        r.who
        and await r.db.scalar(
            select(Follow.id).where(
                Follow.user_id == r.id, Follow.organization_id == oid
            )
        )
    )
    return s.CreatorPage(
        creator=(await svc.creators(r.db, [oid]))[oid],
        bio=row.bio,
        links=[s.Link(**x) for x in row.links],
        followers=await r.db.scalar(
            select(func.count())
            .select_from(Follow)
            .where(Follow.organization_id == oid)
        )
        or 0,
        following=following,
        works=await svc.works(r.db, rows),
        series=await svc.shelves(r.db, rows),
    )


@router.get("/creators/{handle}/picture")
async def picture(
    handle: str, request: Request, db: AsyncSession = Depends(get_db_session)
) -> Response:
    row = await creator(db, handle)
    org = await db.get(Organization, row.organization_id)
    if not org or not org.logo_key:
        raise NotFoundError()
    data = await asyncio.to_thread(request.app.state.storage.get, org.logo_key)
    return Response(data, media_type=org.logo_content_type, headers=MEDIA)


@router.put("/creators/{handle}/follow", status_code=204)
async def follow(handle: str, r: Reader = Depends(member)) -> None:
    row = await creator(r.db, handle)
    await r.db.execute(
        insert(Follow)
        .values(user_id=r.id, organization_id=row.organization_id)
        .on_conflict_do_nothing()
    )
    await r.db.commit()


@router.delete("/creators/{handle}/follow", status_code=204)
async def unfollow(handle: str, r: Reader = Depends(member)) -> None:
    row = await creator(r.db, handle)
    await r.db.execute(
        delete(Follow).where(
            Follow.user_id == r.id, Follow.organization_id == row.organization_id
        )
    )
    await r.db.commit()


@router.get("/library")
async def library(r: Reader = Depends(member)) -> s.Library:
    profile = await r.ensure_profile()
    db = r.db
    seen = (
        await db.execute(
            select(ReadingProgress, PublicationChapter.title, Publication)
            .join(
                PublicationChapter, PublicationChapter.id == ReadingProgress.chapter_id
            )
            .join(Publication, Publication.id == ReadingProgress.publication_id)
            .where(ReadingProgress.user_id == r.id)
            .order_by(ReadingProgress.updated_at.desc())
            .limit(100)
        )
    ).all()
    saved = (
        await db.execute(
            select(Bookmark, PublicationChapter.title, Publication)
            .outerjoin(PublicationChapter, PublicationChapter.id == Bookmark.chapter_id)
            .join(Publication, Publication.id == Bookmark.publication_id)
            .where(Bookmark.user_id == r.id)
            .order_by(Bookmark.updated_at.desc())
            .limit(100)
        )
    ).all()
    # Work that was withdrawn or closed to this reader drops off the shelf.
    held = {p.id: p for _, _, p in [*seen, *saved]}
    shown: dict[UUID, s.Work] = {}
    readable: set[UUID | None] = {None}
    for key, p in held.items():
        try:
            a = await svc.opened(r, p.slug)
            a.check()
        except AppError:
            continue
        readable |= {c.id for c in await svc.chapter_cards(r, a)}
        shown[key] = (await svc.works(db, [p]))[0]
    return s.Library(
        reader=s.ReaderInput.model_validate(profile, from_attributes=True),
        history=[
            s.LibraryItem(
                work=shown[p.id],
                chapter_id=x.chapter_id,
                chapter=title,
                position=x.position,
                completed=x.completed,
                bookmark_id=None,
                at=x.updated_at,
            )
            for x, title, p in seen
            if p.id in shown and x.chapter_id in readable
        ],
        bookmarks=[
            s.LibraryItem(
                work=shown[p.id],
                chapter_id=x.chapter_id,
                chapter=title or "",
                position=x.position,
                completed=False,
                bookmark_id=x.id,
                at=x.updated_at,
            )
            for x, title, p in saved
            if p.id in shown and x.chapter_id in readable
        ],
        following=list(
            (
                await svc.creators(
                    db,
                    await db.scalars(
                        select(Follow.organization_id).where(Follow.user_id == r.id)
                    ),
                )
            ).values()
        ),
    )


@router.put("/library/settings", status_code=204)
async def settings(payload: s.ReaderInput, r: Reader = Depends(member)) -> None:
    profile = await r.ensure_profile()
    for key, value in payload.model_dump().items():
        setattr(profile, key, value)
    await r.db.commit()


@router.delete("/library/history", status_code=204)
async def clear_history(r: Reader = Depends(member)) -> None:
    await r.db.execute(delete(ReadingProgress).where(ReadingProgress.user_id == r.id))
    await r.db.commit()


@router.delete("/library/bookmarks", status_code=204)
async def clear_bookmarks(r: Reader = Depends(member)) -> None:
    await r.db.execute(delete(Bookmark).where(Bookmark.user_id == r.id))
    await r.db.commit()


@router.delete("/library/bookmarks/{key}", status_code=204)
async def remove_bookmark(key: UUID, r: Reader = Depends(member)) -> None:
    await r.db.execute(
        delete(Bookmark).where(Bookmark.id == key, Bookmark.user_id == r.id)
    )
    await r.db.commit()


@router.get("/works/{slug}")
async def work_page(slug: str, r: Reader = Depends(reader)) -> s.WorkPage:
    a = await svc.opened(r, slug)
    p, db = a.p, r.db
    cards = [] if a.gated else await svc.chapter_cards(r, a)

    async def mine(find: Any) -> bool:
        return bool(r.who and await db.scalar(find))

    unread = next((c.id for c in cards if not c.completed and not c.locked), None)
    last = r.who and await db.scalar(
        select(ReadingProgress.chapter_id)
        .where(
            ReadingProgress.user_id == r.id,
            ReadingProgress.publication_id == p.id,
            ReadingProgress.completed.is_(False),
        )
        .order_by(ReadingProgress.updated_at.desc())
        .limit(1)
    )
    open_ids = {c.id for c in cards if not c.locked}
    shelf = []
    if p.series_id and not a.gated:
        shelf = await svc.shelves(
            db,
            list(
                await db.scalars(
                    select(Publication).where(
                        Publication.series_id == p.series_id,
                        svc.listed(await r.mature()),
                    )
                )
            ),
        )
    uid = r.who.user_id if r.who else None
    return s.WorkPage(
        work=(await svc.works(db, [p]))[0],
        direction=p.direction,
        team=a.team,
        live=svc.is_live(p),
        gated=a.gated,
        signed_in=r.who is not None,
        comments_open=p.comments_open,
        likes=await db.scalar(
            select(func.count())
            .select_from(Reaction)
            .where(Reaction.publication_id == p.id)
        )
        or 0,
        liked=await mine(
            select(Reaction.id).where(
                Reaction.publication_id == p.id, Reaction.user_id == uid
            )
        ),
        saved=await mine(
            select(Bookmark.id).where(
                Bookmark.publication_id == p.id,
                Bookmark.user_id == uid,
                Bookmark.chapter_id.is_(None),
            )
        ),
        following=await mine(
            select(Follow.id).where(
                Follow.organization_id == p.organization_id, Follow.user_id == uid
            )
        ),
        chapters=cards,
        resume=last if last in open_ids else unread,
        series=shelf[0] if shelf else None,
    )


@router.get("/works/{slug}/cover")
async def cover(slug: str, request: Request, r: Reader = Depends(reader)) -> Response:
    a = await svc.opened(r, slug)
    a.check()
    if not a.p.cover_key:
        raise NotFoundError()
    return await image(request, a.p.cover_key, "image/jpeg")


@router.get("/works/{slug}/chapters/{key}")
async def read_chapter(
    slug: str, key: UUID, version: UUID | None = None, r: Reader = Depends(reader)
) -> s.ReadChapter:
    a = await svc.opened(r, slug)
    c, v = await svc.chapter(r, a, key, version)
    cards = await svc.chapter_cards(r, a)
    marks: Iterable[Bookmark] = (
        await r.db.scalars(
            select(Bookmark).where(
                Bookmark.user_id == r.id, Bookmark.chapter_id == c.id
            )
        )
        if r.who
        else []
    )
    body = v.content if v else {}
    return s.ReadChapter(
        work=a.p.title,
        kind=a.p.kind,
        direction=a.p.direction,
        chapter=next(x for x in cards if x.id == c.id),
        version_id=v.id if v else None,
        format=v.kind if v else None,
        vertical=body.get("vertical", False),
        blocks=[s.Block(**b) for b in body.get("blocks") or []],
        pages=[
            s.Page(width=x["width"], height=x["height"])
            for x in body.get("pages") or []
        ],
        has_audio="audio" in body,
        bookmarks=[s.BookmarkRead(id=m.id, position=m.position) for m in marks],
        chapters=cards,
    )


@router.get("/works/{slug}/chapters/{key}/media/{name}")
async def content(
    slug: str,
    key: UUID,
    name: str,
    request: Request,
    version: UUID | None = None,
    r: Reader = Depends(reader),
) -> Response:
    """A page by number, or ``video`` or ``audio`` with byte ranges."""
    _, v = await svc.chapter(r, await svc.opened(r, slug), key, version)
    if not v:
        raise AppError("chapter_locked", "This chapter is not open to you", 403)
    storage = request.app.state.storage
    pages = v.content.get("pages") or []
    if name.isdecimal() and len(name) < 5 and int(name) < len(pages):
        page = pages[int(name)]
        return await image(request, page["key"], page["type"])
    if name == "video" and v.kind == "video":
        source, kind = v.content, "video/mp4"
    elif name == "audio" and "audio" in v.content:
        source, kind = v.content["audio"], "audio/mpeg"
    else:
        raise NotFoundError()
    size = source["size"]
    wanted = re.fullmatch(r"bytes=(\d*)-(\d*)", request.headers.get("Range", ""))
    head = {**MEDIA, "Accept-Ranges": "bytes"}
    if not wanted or wanted.groups() == ("", ""):
        data = await asyncio.to_thread(storage.get, source["key"])
        return Response(data, media_type=kind, headers=head)
    first, last = wanted.groups()
    start = int(first) if first else max(0, size - int(last))
    end = min(int(last) if first and last else size - 1, size - 1, start + SPAN - 1)
    if start >= size or end < start:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
    data = await asyncio.to_thread(
        storage.get_range, source["key"], start, end - start + 1
    )
    head["Content-Range"] = f"bytes {start}-{end}/{size}"
    return Response(data, status_code=206, media_type=kind, headers=head)


@router.put("/works/{slug}/chapters/{key}/progress", status_code=204)
async def progress(
    slug: str,
    key: UUID,
    payload: s.Progress,
    request: Request,
    r: Reader = Depends(reader),
) -> None:
    a = await svc.opened(r, slug)
    c, v = await svc.chapter(r, a, key)
    if v:
        count = await limit(request, "views", get_client_ip(request), 1200)
        await svc.record(r, a, c, payload.position, count)


@router.put("/works/{slug}/like", status_code=204)
async def like(slug: str, r: Reader = Depends(member)) -> None:
    a = await svc.opened(r, slug)
    a.check()
    await r.db.execute(
        insert(Reaction)
        .values(user_id=r.id, publication_id=a.p.id)
        .on_conflict_do_nothing()
    )
    await r.db.commit()


@router.delete("/works/{slug}/like", status_code=204)
async def unlike(slug: str, r: Reader = Depends(member)) -> None:
    a = await svc.opened(r, slug)
    await r.db.execute(
        delete(Reaction).where(
            Reaction.user_id == r.id, Reaction.publication_id == a.p.id
        )
    )
    await r.db.commit()


@router.put("/works/{slug}/bookmark")
async def bookmark(
    slug: str, payload: s.SaveInput, r: Reader = Depends(member)
) -> UUID:
    a = await svc.opened(r, slug)
    a.check()
    if payload.chapter_id:
        await svc.chapter(r, a, payload.chapter_id)
    key = await r.db.scalar(
        insert(Bookmark)
        .values(
            user_id=r.id,
            publication_id=a.p.id,
            chapter_id=payload.chapter_id,
            position=payload.position,
        )
        .on_conflict_do_update(
            index_elements=["user_id", "publication_id", "chapter_id"],
            set_={"position": payload.position, "updated_at": func.now()},
        )
        .returning(Bookmark.id)
    )
    await r.db.commit()
    assert key
    return key


@router.delete("/works/{slug}/bookmark", status_code=204)
async def unsave(slug: str, r: Reader = Depends(member)) -> None:
    a = await svc.opened(r, slug)
    await r.db.execute(
        delete(Bookmark).where(
            Bookmark.user_id == r.id,
            Bookmark.publication_id == a.p.id,
            Bookmark.chapter_id.is_(None),
        )
    )
    await r.db.commit()


@router.get("/works/{slug}/comments")
async def comments(
    slug: str, chapter_id: UUID | None = None, r: Reader = Depends(reader)
) -> list[s.CommentRead]:
    a = await svc.opened(r, slug)
    a.check()
    find = (
        select(Comment, ReaderProfile.name)
        .outerjoin(ReaderProfile, ReaderProfile.user_id == Comment.user_id)
        .where(Comment.publication_id == a.p.id, Comment.hidden_at.is_(None))
    )
    if chapter_id:
        find = find.where(Comment.chapter_id == chapter_id)
    rows = await r.db.execute(find.order_by(Comment.created_at.desc()).limit(200))
    return [
        s.CommentRead(
            id=c.id,
            publication_id=c.publication_id,
            chapter_id=c.chapter_id,
            name=name or "Reader",
            body=c.body,
            mine=bool(r.who and c.user_id == r.id),
            hidden=False,
            created_at=c.created_at,
        )
        for c, name in rows.all()
    ]


@router.post("/works/{slug}/comments", status_code=201)
async def comment(
    slug: str, payload: s.CommentInput, request: Request, r: Reader = Depends(member)
) -> UUID:
    a = await svc.opened(r, slug)
    a.check()
    if not a.p.comments_open:
        raise ConflictError("comments_closed", "Comments are closed on this work")
    if r.who and not r.who.email_verified:
        raise AppError("email_unverified", "Confirm your email before commenting", 403)
    if payload.chapter_id:
        _, v = await svc.chapter(r, a, payload.chapter_id)
        if not v:
            raise AppError("chapter_locked", "This chapter is not open to you", 403)
    await throttle(request, "comment", r, 30)
    row = Comment(
        user_id=r.id,
        publication_id=a.p.id,
        chapter_id=payload.chapter_id,
        body=payload.body,
    )
    r.db.add(row)
    await r.db.commit()
    return row.id


@router.delete("/works/{slug}/comments/{key}", status_code=204)
async def remove_comment(slug: str, key: UUID, r: Reader = Depends(member)) -> None:
    await r.db.execute(
        delete(Comment).where(Comment.id == key, Comment.user_id == r.id)
    )
    await r.db.commit()


@router.post("/works/{slug}/reports", status_code=204)
async def report(
    slug: str, payload: s.ReportInput, request: Request, r: Reader = Depends(member)
) -> None:
    a = await svc.opened(r, slug)
    if payload.comment_id and not await r.db.scalar(
        select(Comment.id).where(
            Comment.id == payload.comment_id, Comment.publication_id == a.p.id
        )
    ):
        raise NotFoundError()
    await throttle(request, "report", r, 20)
    await r.db.execute(
        insert(ContentReport)
        .values(
            user_id=r.id, publication_id=a.p.id, status="open", **payload.model_dump()
        )
        .on_conflict_do_nothing()
    )
    await r.db.commit()
