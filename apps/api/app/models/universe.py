from uuid import UUID

from sqlalchemy import (
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    UniverseGenre,
    UniverseRole,
    UniverseStatus,
    UniverseType,
    enum_type,
)


class Universe(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "universes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "organization_id"],
            ["workspaces.id", "workspaces.organization_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("workspace_id", "slug"),
        UniqueConstraint("id", "organization_id"),
        Index(
            "ix_universes_workspace_created_at", "workspace_id", text("created_at DESC")
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    workspace_id: Mapped[UUID] = mapped_column(nullable=False)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    tagline: Mapped[str | None] = mapped_column(String(200), nullable=True)
    custom_genre: Mapped[str | None] = mapped_column(String(80), nullable=True)
    slug: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    genre: Mapped[UniverseGenre] = mapped_column(
        enum_type(UniverseGenre, "universe_genre"), nullable=False
    )
    universe_type: Mapped[UniverseType] = mapped_column(
        enum_type(UniverseType, "universe_type"), nullable=False
    )
    primary_language: Mapped[str] = mapped_column(String(35), nullable=False)
    status: Mapped[UniverseStatus] = mapped_column(
        enum_type(UniverseStatus, "universe_status"),
        nullable=False,
        default=UniverseStatus.DRAFT,
        server_default=UniverseStatus.DRAFT.value,
    )


class UniverseMembership(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "universe_memberships"
    __table_args__ = (UniqueConstraint("universe_id", "user_id"),)

    universe_id: Mapped[UUID] = mapped_column(
        ForeignKey("universes.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[UniverseRole] = mapped_column(
        enum_type(UniverseRole, "universe_role"), nullable=False
    )
