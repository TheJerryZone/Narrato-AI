"""Versioned motion production. Artwork, clips and audio stay in asset storage."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.architect import universe_fk_constraint
from app.models.story import Attributed


class AnimationProject(Attributed, Base):
    __tablename__ = "animation_projects"
    __table_args__ = (
        universe_fk_constraint(),
        Index("ix_animation_shelf", "universe_id", "updated_at"),
    )
    organization_id: Mapped[UUID]
    universe_id: Mapped[UUID]
    title: Mapped[str]
    technique: Mapped[str]
    version: Mapped[int]
    visual_project_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("visual_projects.id", ondelete="SET NULL")
    )
    story_id: Mapped[UUID | None] = mapped_column(ForeignKey("stories.id"))
    source_id: Mapped[UUID | None] = mapped_column(ForeignKey("story_versions.id"))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AnimationEntry(Attributed):
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("animation_projects.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int]


class AnimationVersion(AnimationEntry, Base):
    __tablename__ = "animation_versions"
    __table_args__ = (UniqueConstraint("project_id", "version"),)
    note: Mapped[str]
    reel: Mapped[dict[str, Any]] = mapped_column(JSONB)


class AnimationAssetLink(AnimationEntry, Base):
    __tablename__ = "animation_asset_links"
    __table_args__ = (UniqueConstraint("project_id", "asset_id"),)
    asset_id: Mapped[UUID] = mapped_column(
        ForeignKey("universe_assets.id", ondelete="CASCADE"), index=True
    )


class MotionGeneration(AnimationEntry, Base):
    __tablename__ = "animation_generations"
    __table_args__ = (Index("ix_animation_queue", "status", "created_at"),)
    kind: Mapped[str]
    shot_id: Mapped[UUID | None] = mapped_column(index=True)
    status: Mapped[str]
    provider: Mapped[str]
    model: Mapped[str]
    prompt: Mapped[str]
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB)
    attempts: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None]
    cost: Mapped[str | None]
    result_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("universe_assets.id", ondelete="SET NULL")
    )
    decided_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class RenderJob(AnimationEntry, Base):
    __tablename__ = "animation_renders"
    __table_args__ = (Index("ix_animation_render_queue", "status", "created_at"),)
    status: Mapped[str]
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB)
    progress: Mapped[int] = mapped_column(default=0)
    attempts: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None]
    storage_key: Mapped[str | None]
    size: Mapped[int | None]


class MotionFinding(AnimationEntry, Base):
    __tablename__ = "animation_findings"
    shot_id: Mapped[UUID | None]
    clip_id: Mapped[UUID | None]
    at_ms: Mapped[int | None]
    evidence: Mapped[str]
    remedy: Mapped[str]
    origin: Mapped[str]
    status: Mapped[str] = mapped_column(default="open")
    decided_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class CharacterMotionProfile(Attributed, Base):
    __tablename__ = "character_motion_profiles"
    __table_args__ = (universe_fk_constraint(),)
    organization_id: Mapped[UUID]
    universe_id: Mapped[UUID] = mapped_column(index=True)
    character_id: Mapped[UUID] = mapped_column(
        ForeignKey("universe_entities.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str]
    model_sheet: Mapped[dict[str, Any]] = mapped_column(JSONB)
    motions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
