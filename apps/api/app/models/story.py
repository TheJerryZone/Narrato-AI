"""Copy-on-write manuscripts: each cut orders immutable revisions, not copies of the prose."""

from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.architect import universe_fk_constraint


class Attributed(UUIDPrimaryKeyMixin, TimestampMixin):
    author_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class Story(Attributed, Base):
    __tablename__ = "stories"
    __table_args__ = (
        universe_fk_constraint(),
        Index("ix_story_shelf", "universe_id", "updated_at"),
    )
    universe_id: Mapped[UUID]
    organization_id: Mapped[UUID]
    title: Mapped[str] = mapped_column(String(240))
    format: Mapped[str]


class NarrativeBranch(Attributed, Base):
    __tablename__ = "narrative_branches"
    __table_args__ = (
        Index(
            "uq_story_main", "story_id", unique=True, postgresql_where=text("official")
        ),
        CheckConstraint("not (official and abandoned)", name="active_main"),
    )
    story_id: Mapped[UUID] = mapped_column(
        ForeignKey("stories.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str]
    fork_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("story_versions.id", use_alter=True, ondelete="SET NULL")
    )
    official: Mapped[bool] = mapped_column(default=False)
    abandoned: Mapped[bool] = mapped_column(default=False)
    version: Mapped[int] = mapped_column(default=0)


class SectionRevision(Attributed, Base):
    __tablename__ = "story_sections"
    __table_args__ = (Index("ix_story_item", "story_id", "item_id"),)
    story_id: Mapped[UUID] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"))
    item_id: Mapped[UUID]
    kind: Mapped[str]
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)


class SectionEntity(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "story_section_entities"
    __table_args__ = (UniqueConstraint("section_id", "entity_id"),)
    section_id: Mapped[UUID] = mapped_column(
        ForeignKey("story_sections.id", ondelete="CASCADE")
    )
    entity_id: Mapped[UUID] = mapped_column(
        ForeignKey("universe_entities.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str]


class StoryVersion(Attributed, Base):
    __tablename__ = "story_versions"
    __table_args__ = (UniqueConstraint("branch_id", "version"),)
    branch_id: Mapped[UUID] = mapped_column(
        ForeignKey("narrative_branches.id", ondelete="CASCADE")
    )
    version: Mapped[int]
    note: Mapped[str]
    manifest: Mapped[list[str]] = mapped_column(JSONB)
    changed: Mapped[list[str]] = mapped_column(JSONB)


class StoryEntry(Attributed):
    version_id: Mapped[UUID] = mapped_column(
        ForeignKey("story_versions.id", ondelete="CASCADE"), index=True
    )
    item_id: Mapped[UUID | None]


class StoryApproval(StoryEntry, Base):
    __tablename__ = "story_approvals"
    __table_args__ = (
        Index(
            "uq_story_signoff",
            "version_id",
            "item_id",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
    )
    note: Mapped[str]


class StoryComment(StoryEntry, Base):
    __tablename__ = "story_comments"
    body: Mapped[str]
    resolved: Mapped[bool] = mapped_column(default=False)


class AIWritingSession(StoryEntry, Base):
    __tablename__ = "ai_writing_sessions"
    task: Mapped[str]
    provider: Mapped[str]
    model: Mapped[str]
    usage: Mapped[dict[str, Any]] = mapped_column(JSONB)
    direction: Mapped[str]
    error: Mapped[str | None]


class StorySuggestion(StoryEntry, Base):
    __tablename__ = "story_suggestions"
    session_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("ai_writing_sessions.id", ondelete="CASCADE")
    )
    status: Mapped[str] = mapped_column(default="pending")
    summary: Mapped[str]
    proposal: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    decided_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class StoryConsistencyReport(StoryEntry, Base):
    __tablename__ = "story_consistency_reports"
    session_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("ai_writing_sessions.id", ondelete="CASCADE")
    )
    area: Mapped[str]
    severity: Mapped[str]
    evidence: Mapped[list[dict[str, str]]] = mapped_column(JSONB)
    body: Mapped[str]
    solution: Mapped[str]
    status: Mapped[str] = mapped_column(default="open")
