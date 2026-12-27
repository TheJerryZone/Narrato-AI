"""Who may read what, and the reader's own shelf."""

import hashlib
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, and_, exists, func, literal, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.principal import Principal
from app.authz.catalog import PermissionKey as P
from app.authz.service import resolve_universe_access
from app.core.errors import AppError, AuthenticationRequiredError, NotFoundError
from app.models.organization import Organization, OrganizationMembership
from app.models.publishing import (
    ContentEntitlement,
    CreatorProfile,
    Publication,
    PublicationChapter,
    PublicationSeries,
    PublicationVersion,
    ReaderProfile,
    ReadingEvent,
    ReadingProgress,
)
from app.models.user import User
from app.publishing import schemas as s
from app.publishing import service as svc

FINISHED = 0.98


def released() -> ColumnElement[bool]:
    return and_(
        Publication.status == "published",
        Publication.blocked_at.is_(None),
        Publication.release_at <= func.now(),
    )


def chapter_live() -> ColumnElement[bool]:
    return and_(
        PublicationChapter.status == "published",
        PublicationChapter.live_id.is_not(None),
        PublicationChapter.release_at <= func.now(),
    )


def is_live(row: Publication | PublicationChapter) -> bool:
    return bool(
        row.status == "published"
        and row.release_at
        and row.release_at <= datetime.now(UTC)
    )


class Reader:
    def __init__(self, db: AsyncSession, who: Principal | None, device: str) -> None:
        self.db = db
        self.who = who
        self.device = device
        self._profile: ReaderProfile | None = None

    @property
    def id(self) -> UUID:
        if not self.who:
            raise AuthenticationRequiredError()
        return self.who.user_id

    async def profile(self) -> ReaderProfile | None:
        if self.who and not self._profile:
            self._profile = await self.db.get(ReaderProfile, self.who.user_id)
        return self._profile

    async def ensure_profile(self) -> ReaderProfile:
        if found := await self.profile():
            return found
        name = await self.db.scalar(select(User.display_name).where(User.id == self.id))
        await self.db.execute(
            insert(ReaderProfile)
            .values(user_id=self.id, name=(name or "Reader")[:80])
            .on_conflict_do_nothing()
        )
        self._profile = await self.db.get(ReaderProfile, self.id)
        assert self._profile
        return self._profile

    async def mature(self) -> bool:
        profile = await self.profile()
        return bool(profile and profile.show_mature)

    async def key(self) -> str | None:
        """A one-way id for counting. History-off readers count by device."""
        profile = await self.profile()
        if self.who and (not profile or profile.keep_history):
            source = f"user:{self.who.user_id}"
        elif self.device:
            source = f"device:{self.device}"
        else:
            return None
        return hashlib.sha256(source.encode()).hexdigest()


class Access:
    """One reader's rights over one publication."""

    def __init__(self, p: Publication, team: bool, grant: str | None, open_: bool):
        self.p = p
        self.team = team
        self.grant = grant
        self.gated = not open_

    def locked(self, c: PublicationChapter) -> bool:
        paid = "paid" in (self.p.access, c.access)
        return paid and not self.team and self.grant != "grant"

    def check(self) -> None:
        if self.gated:
            raise AppError("mature_content", "Turn on mature work to read this", 403)


async def is_team(db: AsyncSession, who: Principal | None, p: Publication) -> bool:
    """Previews follow the same workspace access as the studios."""
    if not who:
        return False
    try:
        await resolve_universe_access(db, who, p.universe_id, P.UNIVERSES_READ)
    except AppError:
        return False
    return True


async def is_insider(db: AsyncSession, who: Principal | None, oid: UUID) -> bool:
    return bool(
        who
        and await db.scalar(
            select(OrganizationMembership.id).where(
                OrganizationMembership.organization_id == oid,
                OrganizationMembership.user_id == who.user_id,
            )
        )
    )


async def opened(r: Reader, slug: str) -> Access:
    p = await r.db.scalar(select(Publication).where(Publication.slug == slug))
    if not p or p.blocked_at:
        raise NotFoundError()
    team = await is_team(r.db, r.who, p)
    grant = None
    if r.who and r.who.email_verified:
        grant = await r.db.scalar(
            select(ContentEntitlement.source).where(
                ContentEntitlement.publication_id == p.id,
                ContentEntitlement.email == r.who.email.lower(),
            )
        )
    if not team and (
        not is_live(p)
        or p.visibility == "private"
        or (p.visibility == "invite" and not grant)
    ):
        raise NotFoundError()
    return Access(p, team, grant, team or p.age_rating != "mature" or await r.mature())


async def chapter(
    r: Reader, a: Access, key: UUID, version: UUID | None = None
) -> tuple[PublicationChapter, PublicationVersion | None]:
    """The version a reader gets. Teams may preview any version."""
    a.check()
    c = await r.db.scalar(
        select(PublicationChapter).where(
            PublicationChapter.id == key, PublicationChapter.publication_id == a.p.id
        )
    )
    if not c or not (a.team or (is_live(c) and c.live_id)):
        raise NotFoundError()
    if a.locked(c):
        return c, None
    wanted = version or c.live_id
    if not a.team and wanted != c.live_id:
        raise NotFoundError()
    q = select(PublicationVersion).where(
        PublicationVersion.chapter_id == c.id, PublicationVersion.status == "ready"
    )
    q = (
        q.where(PublicationVersion.id == wanted)
        if wanted
        else q.order_by(PublicationVersion.version.desc()).limit(1)
    )
    v = await r.db.scalar(q)
    if not v:
        raise NotFoundError()
    return c, v


async def chapter_cards(r: Reader, a: Access) -> list[s.ChapterCard]:
    rows = [
        c
        for c in await svc.ordered(r.db, a.p.id)
        if a.team or (is_live(c) and c.live_id)
    ]
    seen: dict[UUID, ReadingProgress] = {}
    if r.who:
        seen = {
            x.chapter_id: x
            for x in await r.db.scalars(
                select(ReadingProgress).where(
                    ReadingProgress.user_id == r.id,
                    ReadingProgress.publication_id == a.p.id,
                )
            )
        }
    return [
        s.ChapterCard(
            id=c.id,
            number=c.number,
            title=c.title,
            part=c.part,
            part_title=c.part_title,
            released_at=c.release_at,
            locked=a.locked(c),
            live=is_live(c) and c.live_id is not None,
            progress=seen[c.id].position if c.id in seen else 0,
            completed=c.id in seen and seen[c.id].completed,
        )
        for c in rows
    ]


async def creators(db: AsyncSession, ids: Iterable[UUID]) -> dict[UUID, s.Creator]:
    rows = await db.execute(
        select(CreatorProfile, Organization.logo_key)
        .join(Organization, Organization.id == CreatorProfile.organization_id)
        .where(CreatorProfile.organization_id.in_(set(ids)))
    )
    return {
        c.organization_id: s.Creator(
            handle=c.handle, name=c.name, has_picture=logo is not None
        )
        for c, logo in rows.all()
    }


async def recent_readers(db: AsyncSession, ids: Iterable[UUID]) -> dict[UUID, int]:
    since = datetime.now(UTC).date() - timedelta(days=6)
    rows = await db.execute(
        select(ReadingEvent.publication_id, func.count(ReadingEvent.reader.distinct()))
        .where(ReadingEvent.publication_id.in_(set(ids)), ReadingEvent.day >= since)
        .group_by(ReadingEvent.publication_id)
    )
    return {k: n for k, n in rows.all()}


async def works(db: AsyncSession, rows: Iterable[Publication]) -> list[s.Work]:
    held = list(rows)
    ids = [p.id for p in held]
    people = await creators(db, (p.organization_id for p in held))
    recent = await recent_readers(db, ids)
    counted = await db.execute(
        select(PublicationChapter.publication_id, func.count())
        .where(PublicationChapter.publication_id.in_(ids), chapter_live())
        .group_by(PublicationChapter.publication_id)
    )
    counts = {k: n for k, n in counted.all()}
    same = (
        "slug", "kind", "title", "description", "author", "genre", "tags",
        "language", "age_rating",
    )  # fmt: skip
    return [
        s.Work(
            **{k: getattr(p, k) for k in same},
            has_cover=p.cover_key is not None,
            released_at=p.release_at,
            chapters=counts.get(p.id, 0),
            recent_readers=recent.get(p.id, 0),
            creator=people.get(p.organization_id),
        )
        for p in held
    ]


def listed(mature: bool) -> ColumnElement[bool]:
    """Public work with something to read."""
    rule = and_(
        released(),
        Publication.visibility == "public",
        exists().where(
            PublicationChapter.publication_id == Publication.id, chapter_live()
        ),
    )
    return rule if mature else and_(rule, Publication.age_rating != "mature")


async def shelves(db: AsyncSession, rows: list[Publication]) -> list[s.SeriesShelf]:
    grouped: dict[UUID, list[Publication]] = {}
    for p in rows:
        if p.series_id:
            grouped.setdefault(p.series_id, []).append(p)
    found = await db.scalars(
        select(PublicationSeries)
        .where(PublicationSeries.id.in_(grouped))
        .order_by(PublicationSeries.title)
    )
    return [
        s.SeriesShelf(
            title=x.title,
            description=x.description,
            works=await works(
                db, sorted(grouped[x.id], key=lambda p: (p.series_position, p.title))
            ),
        )
        for x in found
    ]


async def record(
    r: Reader, a: Access, c: PublicationChapter, position: float, count: bool
) -> None:
    """Save the reader's place, and count the view if they are not on the team."""
    finished = position >= FINISHED
    if r.who and (await r.ensure_profile()).keep_history:
        q: Any = insert(ReadingProgress).values(
            user_id=r.id,
            publication_id=a.p.id,
            chapter_id=c.id,
            position=position,
            completed=finished,
        )
        await r.db.execute(
            q.on_conflict_do_update(
                index_elements=["user_id", "chapter_id"],
                set_={
                    "position": position,
                    "completed": or_(ReadingProgress.completed, literal(finished)),
                    "updated_at": func.now(),
                },
            )
        )
    key = await r.key()
    inside = a.team or await is_insider(r.db, r.who, a.p.organization_id)
    if count and key and not inside and is_live(a.p) and is_live(c):
        for kind in ("view", "complete") if finished else ("view",):
            await r.db.execute(
                insert(ReadingEvent)
                .values(
                    publication_id=a.p.id,
                    chapter_id=c.id,
                    reader=key,
                    kind=kind,
                    day=datetime.now(UTC).date(),
                )
                .on_conflict_do_nothing()
            )
    await r.db.commit()
