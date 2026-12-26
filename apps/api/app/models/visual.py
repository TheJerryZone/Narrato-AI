"""Versioned visual production instructions. Artwork stays in asset storage."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.architect import universe_fk_constraint
from app.models.story import Attributed


class VisualProject(Attributed, Base):
    __tablename__ = "visual_projects"
    __table_args__ = (
        universe_fk_constraint(),
        Index("ix_visual_shelf", "universe_id", "updated_at"),
    )
    organization_id: Mapped[UUID]
    universe_id: Mapped[UUID]
    title: Mapped[str]
    format: Mapped[str]
    version: Mapped[int]
    story_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "stories.id",
        )
    )
    source_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "story_versions.id",
        )
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StyleProfile(Attributed, Base):
    __tablename__ = "visual_styles"
    __table_args__ = (universe_fk_constraint(),)
    organization_id: Mapped[UUID]
    universe_id: Mapped[UUID] = mapped_column(index=True)
    title: Mapped[str]
    direction: Mapped[dict[str, Any]] = mapped_column(JSONB)


class ProductionEntry(Attributed):
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("visual_projects.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int]


class VisualCut(ProductionEntry, Base):
    __tablename__ = "visual_cuts"
    __table_args__ = (UniqueConstraint("project_id", "version"),)
    note: Mapped[str]
    board: Mapped[dict[str, Any]] = mapped_column(JSONB)


class VisualApproval(ProductionEntry, Base):
    __tablename__ = "visual_approvals"
    __table_args__ = (
        Index(
            "uq_visual_lock",
            "project_id",
            "panel_id",
            unique=True,
            postgresql_where=text("released_at IS NULL"),
        ),
    )
    panel_id: Mapped[UUID]
    asset_id: Mapped[UUID] = mapped_column(
        ForeignKey("universe_assets.id", ondelete="CASCADE")
    )
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class FrameJob(ProductionEntry, Base):
    __tablename__ = "visual_frame_jobs"
    __table_args__ = (Index("ix_visual_queue", "status", "created_at"),)
    panel_id: Mapped[UUID] = mapped_column(index=True)
    status: Mapped[str]
    provider: Mapped[str]
    model: Mapped[str]
    prompt: Mapped[str]
    references: Mapped[list[str]] = mapped_column(JSONB)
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


class VisualConsistencyReport(ProductionEntry, Base):
    __tablename__ = "visual_findings"
    panel_id: Mapped[UUID | None]
    page_id: Mapped[UUID | None]
    evidence: Mapped[str]
    remedy: Mapped[str]
    origin: Mapped[str]
    status: Mapped[str] = mapped_column(default="open")
    decided_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class ExportJob(ProductionEntry, Base):
    __tablename__ = "visual_exports"
    target: Mapped[str]
    profile: Mapped[str]
    status: Mapped[str]
    size: Mapped[int | None]


class VisualAssetLink(ProductionEntry, Base):
    __tablename__ = "visual_asset_links"
    __table_args__ = (UniqueConstraint("project_id", "asset_id"),)
    asset_id: Mapped[UUID] = mapped_column(
        ForeignKey("universe_assets.id", ondelete="CASCADE"), index=True
    )
