"""Released work. Published versions are frozen copies, separate from the studios."""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.architect import universe_fk_constraint
from app.models.story import Attributed


class CreatorProfile(TimestampMixin, Base):
    """One public page per organization. Its picture is the organization logo."""

    __tablename__ = "creator_profiles"
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True
    )
    handle: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    bio: Mapped[str]
    links: Mapped[list[dict[str, str]]] = mapped_column(JSONB)


class PublicationSeries(Attributed, Base):
    __tablename__ = "publication_series"
    __table_args__ = (universe_fk_constraint(),)
    organization_id: Mapped[UUID] = mapped_column(index=True)
    universe_id: Mapped[UUID] = mapped_column(index=True)
    title: Mapped[str]
    description: Mapped[str]


class Publication(Attributed, Base):
    __tablename__ = "publications"
    __table_args__ = (
        universe_fk_constraint(),
        Index("ix_publication_shelf", "organization_id", "updated_at"),
        Index("ix_publication_discovery", "visibility", "status", "release_at"),
        CheckConstraint("status IN ('draft','published','archived')", name="status"),
        CheckConstraint(
            "visibility IN ('private','unlisted','public','invite')", name="visibility"
        ),
        CheckConstraint("access IN ('free','paid')", name="access"),
    )
    organization_id: Mapped[UUID]
    universe_id: Mapped[UUID] = mapped_column(index=True)
    series_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("publication_series.id", ondelete="SET NULL"), index=True
    )
    series_position: Mapped[int] = mapped_column(default=1)
    # Ends in a random token, so an unlisted link cannot be guessed.
    slug: Mapped[str] = mapped_column(unique=True)
    version: Mapped[int] = mapped_column(default=1)
    kind: Mapped[str]
    title: Mapped[str]
    description: Mapped[str]
    author: Mapped[str]
    genre: Mapped[str]
    tags: Mapped[list[str]] = mapped_column(JSONB)
    language: Mapped[str]
    age_rating: Mapped[str]
    direction: Mapped[str]
    cover_key: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="draft")
    visibility: Mapped[str] = mapped_column(default="private")
    release_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    access: Mapped[str] = mapped_column(default="free")
    comments_open: Mapped[bool] = mapped_column(default=True)
    featured: Mapped[bool] = mapped_column(default=False)
    # Set by a Narrato operator, never by the studio.
    blocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PublicationEntry:
    publication_id: Mapped[UUID] = mapped_column(
        ForeignKey("publications.id", ondelete="CASCADE"), index=True
    )


class PublicationChapter(PublicationEntry, Attributed, Base):
    """A chapter or episode. ``part`` is its volume or season."""

    __tablename__ = "publication_chapters"
    __table_args__ = (
        CheckConstraint("status IN ('draft','published')", name="status"),
        CheckConstraint("access IN ('free','paid')", name="access"),
    )
    position: Mapped[int]
    number: Mapped[str]
    title: Mapped[str]
    part: Mapped[int | None]
    part_title: Mapped[str]
    status: Mapped[str] = mapped_column(default="draft")
    release_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    access: Mapped[str] = mapped_column(default="free")
    live_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "publication_versions.id",
            name="fk_publication_chapters_live_id",
            use_alter=True,
            ondelete="SET NULL",
        )
    )


class PublicationVersion(Attributed, Base):
    """Frozen content: text blocks, page images or a video."""

    __tablename__ = "publication_versions"
    __table_args__ = (UniqueConstraint("chapter_id", "version"),)
    chapter_id: Mapped[UUID] = mapped_column(
        ForeignKey("publication_chapters.id", ondelete="CASCADE")
    )
    version: Mapped[int]
    status: Mapped[str]
    kind: Mapped[str]
    note: Mapped[str]
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)
    story_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("stories.id", ondelete="SET NULL")
    )
    visual_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("visual_projects.id", ondelete="SET NULL")
    )
    animation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("animation_projects.id", ondelete="SET NULL")
    )
    audio_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("audio_projects.id", ondelete="SET NULL")
    )


class ContentEntitlement(PublicationEntry, Attributed, Base):
    """Access given to one reader. A payment provider would add rows here too."""

    __tablename__ = "content_entitlements"
    __table_args__ = (UniqueConstraint("publication_id", "email"),)
    email: Mapped[str] = mapped_column(index=True)
    source: Mapped[str] = mapped_column(default="invite")


class ReaderProfile(TimestampMixin, Base):
    __tablename__ = "reader_profiles"
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    name: Mapped[str]
    keep_history: Mapped[bool] = mapped_column(default=True)
    show_mature: Mapped[bool] = mapped_column(default=False)


class ReaderEntry(UUIDPrimaryKeyMixin, TimestampMixin, PublicationEntry):
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )


class ReadingProgress(ReaderEntry, Base):
    __tablename__ = "reading_progress"
    __table_args__ = (UniqueConstraint("user_id", "chapter_id"),)
    chapter_id: Mapped[UUID] = mapped_column(
        ForeignKey("publication_chapters.id", ondelete="CASCADE")
    )
    position: Mapped[float]
    completed: Mapped[bool]


class Bookmark(ReaderEntry, Base):
    """A saved publication, or a place in a chapter."""

    __tablename__ = "bookmarks"
    __table_args__ = (
        Index(
            "uq_bookmark",
            "user_id",
            "publication_id",
            "chapter_id",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
    )
    chapter_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("publication_chapters.id", ondelete="CASCADE")
    )
    position: Mapped[float]


class Reaction(ReaderEntry, Base):
    __tablename__ = "reactions"
    __table_args__ = (UniqueConstraint("user_id", "publication_id"),)


class Comment(ReaderEntry, Base):
    __tablename__ = "publication_comments"
    chapter_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("publication_chapters.id", ondelete="CASCADE")
    )
    body: Mapped[str]
    hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Follow(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "follows"
    __table_args__ = (UniqueConstraint("user_id", "organization_id"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("creator_profiles.organization_id", ondelete="CASCADE"), index=True
    )


class ContentReport(ReaderEntry, Base):
    __tablename__ = "content_reports"
    __table_args__ = (
        Index(
            "uq_open_report",
            "user_id",
            "publication_id",
            "comment_id",
            unique=True,
            postgresql_where=text("status = 'open'"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    comment_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("publication_comments.id", ondelete="CASCADE")
    )
    reason: Mapped[str]
    detail: Mapped[str]
    status: Mapped[str] = mapped_column(default="open")


class ReadingEvent(UUIDPrimaryKeyMixin, PublicationEntry, Base):
    """At most one view and one completion per reader, chapter and day."""

    __tablename__ = "reading_events"
    __table_args__ = (
        UniqueConstraint("chapter_id", "reader", "kind", "day"),
        Index("ix_reading_recent", "day", "publication_id"),
    )
    chapter_id: Mapped[UUID] = mapped_column(
        ForeignKey("publication_chapters.id", ondelete="CASCADE")
    )
    reader: Mapped[str]
    kind: Mapped[str]
    day: Mapped[date]
