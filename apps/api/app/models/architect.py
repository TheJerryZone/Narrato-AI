from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    AIGenerationKind,
    AIGenerationStatus,
    AISuggestionKind,
    AISuggestionStatus,
    AssetKind,
    AtlasGeometryType,
    AtlasLayerKind,
    CanonStatus,
    EntityOrigin,
    EntityType,
    VersionOperation,
    VersionSource,
    WorldConfiguration,
    enum_type,
)


def universe_fk_constraint() -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["universe_id", "organization_id"],
        ["universes.id", "universes.organization_id"],
        ondelete="CASCADE",
    )


class UniverseSettings(TimestampMixin, Base):
    __tablename__ = "universe_settings"
    __table_args__ = (universe_fk_constraint(),)

    universe_id: Mapped[UUID] = mapped_column(primary_key=True)
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    core_concept: Mapped[str | None] = mapped_column(Text, nullable=True)
    subgenres: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    narrative_tone: Mapped[str | None] = mapped_column(String(120), nullable=True)
    intended_audience: Mapped[str | None] = mapped_column(String(120), nullable=True)
    inspiration_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    world_configuration: Mapped[WorldConfiguration | None] = mapped_column(
        enum_type(WorldConfiguration, "world_configuration"), nullable=True
    )
    world_configuration_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    differentiator: Mapped[str | None] = mapped_column(Text, nullable=True)
    central_conflict: Mapped[str | None] = mapped_column(Text, nullable=True)
    world_uniqueness: Mapped[str | None] = mapped_column(Text, nullable=True)
    defining_rules: Mapped[str | None] = mapped_column(Text, nullable=True)
    audience_emotion: Mapped[str | None] = mapped_column(Text, nullable=True)
    calendar_name: Mapped[str] = mapped_column(
        String(80), nullable=False, server_default="Standard reckoning"
    )
    time_unit_label: Mapped[str] = mapped_column(
        String(40), nullable=False, server_default="year"
    )
    epoch_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("1")
    )


class UniverseEntity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "universe_entities"
    __table_args__ = (
        universe_fk_constraint(),
        ForeignKeyConstraint(
            ["parent_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "universe_id"),
        Index(
            "ix_universe_entities_universe_type",
            "universe_id",
            "entity_type",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_universe_entities_parent", "universe_id", "parent_id"),
        Index(
            "ix_universe_entities_chronology",
            "universe_id",
            "sort_key",
            postgresql_where=text(
                "entity_type IN ('historical_event','historical_period') AND deleted_at IS NULL"
            ),
        ),
        Index(
            "ix_universe_entities_text",
            text(
                "to_tsvector('simple'::regconfig, (name::text || ' '::text) || COALESCE(summary, ''::character varying)::text)"
            ),
            postgresql_using="gin",
        ),
        Index(
            "uq_universe_entities_name",
            "universe_id",
            "entity_type",
            text("coalesce(parent_id, '00000000-0000-0000-0000-000000000000'::uuid)"),
            text("lower(name)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        CheckConstraint(
            "end_sort_key IS NULL OR sort_key IS NULL OR end_sort_key >= sort_key",
            name="sort_range_order",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    universe_id: Mapped[UUID] = mapped_column(nullable=False)
    entity_type: Mapped[EntityType] = mapped_column(
        enum_type(EntityType, "entity_type"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_id: Mapped[UUID | None] = mapped_column(nullable=True)
    attributes: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    canon_status: Mapped[CanonStatus] = mapped_column(
        enum_type(CanonStatus, "canon_status"), nullable=False, server_default="draft"
    )
    importance: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    sort_key: Mapped[float | None] = mapped_column(Numeric(24, 6), nullable=True)
    end_sort_key: Mapped[float | None] = mapped_column(Numeric(24, 6), nullable=True)
    display_date: Mapped[str | None] = mapped_column(String(120), nullable=True)
    origin: Mapped[EntityOrigin] = mapped_column(
        enum_type(EntityOrigin, "entity_origin"),
        nullable=False,
        server_default="manual",
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("1")
    )
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    deleted_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    deleted_by_operation_id: Mapped[UUID | None] = mapped_column(nullable=True)


class EntityRelationship(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "entity_relationships"
    __table_args__ = (
        universe_fk_constraint(),
        ForeignKeyConstraint(
            ["source_entity_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["target_entity_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            ondelete="RESTRICT",
        ),
        Index("ix_entity_relationships_source", "universe_id", "source_entity_id"),
        Index("ix_entity_relationships_target", "universe_id", "target_entity_id"),
        Index(
            "uq_entity_relationships_key",
            "universe_id",
            "source_entity_id",
            "target_entity_id",
            "relationship_type",
            text("coalesce(lower(label), '')"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        CheckConstraint("source_entity_id <> target_entity_id", name="no_self_link"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    universe_id: Mapped[UUID] = mapped_column(nullable=False)
    source_entity_id: Mapped[UUID] = mapped_column(nullable=False)
    target_entity_id: Mapped[UUID] = mapped_column(nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(40), nullable=False)
    label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_directional: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    intensity: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    canon_status: Mapped[CanonStatus] = mapped_column(
        enum_type(CanonStatus, "canon_status"), nullable=False, server_default="draft"
    )
    valid_from_sort_key: Mapped[float | None] = mapped_column(
        Numeric(24, 6), nullable=True
    )
    valid_to_sort_key: Mapped[float | None] = mapped_column(
        Numeric(24, 6), nullable=True
    )
    origin: Mapped[EntityOrigin] = mapped_column(
        enum_type(EntityOrigin, "entity_origin"),
        nullable=False,
        server_default="manual",
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("1")
    )
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    deleted_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    deleted_by_operation_id: Mapped[UUID | None] = mapped_column(nullable=True)


class UniverseVersion(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "universe_versions"
    __table_args__ = (
        universe_fk_constraint(),
        CheckConstraint(
            "num_nonnulls(entity_id, relationship_id) = 1", name="one_subject"
        ),
        UniqueConstraint("entity_id", "version"),
        UniqueConstraint("relationship_id", "version"),
        Index(
            "ix_universe_versions_universe_created",
            "universe_id",
            text("created_at DESC"),
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    universe_id: Mapped[UUID] = mapped_column(nullable=False)
    entity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("universe_entities.id", ondelete="CASCADE"), nullable=True
    )
    relationship_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("entity_relationships.id", ondelete="CASCADE"), nullable=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    operation: Mapped[VersionOperation] = mapped_column(
        enum_type(VersionOperation, "version_operation"), nullable=False
    )
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    changed_fields: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    actor_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[VersionSource] = mapped_column(
        enum_type(VersionSource, "version_source"),
        nullable=False,
        server_default="manual",
    )
    suggestion_id: Mapped[UUID | None] = mapped_column(nullable=True)
    operation_id: Mapped[UUID | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class AtlasMap(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "atlas_maps"
    __table_args__ = (
        universe_fk_constraint(),
        UniqueConstraint("universe_id", "world_entity_id"),
        UniqueConstraint("id", "universe_id"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    universe_id: Mapped[UUID] = mapped_column(nullable=False)
    world_entity_id: Mapped[UUID] = mapped_column(
        ForeignKey("universe_entities.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    width: Mapped[float] = mapped_column(
        Numeric(12, 3), nullable=False, server_default=text("1000")
    )
    height: Mapped[float] = mapped_column(
        Numeric(12, 3), nullable=False, server_default=text("1000")
    )
    unit_label: Mapped[str] = mapped_column(
        String(40), nullable=False, server_default="league"
    )
    background_asset_id: Mapped[UUID | None] = mapped_column(nullable=True)
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("1")
    )


class AtlasLayer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "atlas_layers"
    __table_args__ = (
        ForeignKeyConstraint(
            ["map_id", "universe_id"],
            ["atlas_maps.id", "atlas_maps.universe_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("map_id", "name"),
        UniqueConstraint("id", "map_id"),
        Index("ix_atlas_layers_map_order", "map_id", "sort_order"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    universe_id: Mapped[UUID] = mapped_column(nullable=False)
    map_id: Mapped[UUID] = mapped_column(nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    kind: Mapped[AtlasLayerKind] = mapped_column(
        enum_type(AtlasLayerKind, "atlas_layer_kind"),
        nullable=False,
        server_default="custom",
    )
    color: Mapped[str] = mapped_column(
        String(7), nullable=False, server_default="#8fb4ff"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    is_visible_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )


class AtlasFeature(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "atlas_features"
    __table_args__ = (
        ForeignKeyConstraint(
            ["map_id", "universe_id"],
            ["atlas_maps.id", "atlas_maps.universe_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["layer_id", "map_id"],
            ["atlas_layers.id", "atlas_layers.map_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["entity_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("map_id", "entity_id"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    universe_id: Mapped[UUID] = mapped_column(nullable=False)
    map_id: Mapped[UUID] = mapped_column(nullable=False)
    layer_id: Mapped[UUID] = mapped_column(nullable=False)
    entity_id: Mapped[UUID] = mapped_column(nullable=False)
    geometry_type: Mapped[AtlasGeometryType] = mapped_column(
        enum_type(AtlasGeometryType, "atlas_geometry_type"), nullable=False
    )
    coordinates: Mapped[list[Any]] = mapped_column(JSONB, nullable=False)
    label_override: Mapped[str | None] = mapped_column(String(160), nullable=True)
    style: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class UniverseAsset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "universe_assets"
    __table_args__ = (
        universe_fk_constraint(),
        Index(
            "ix_universe_assets_universe_created",
            "universe_id",
            text("created_at DESC"),
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    universe_id: Mapped[UUID] = mapped_column(nullable=False)
    entity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("universe_entities.id", ondelete="SET NULL"), nullable=True
    )
    kind: Mapped[AssetKind] = mapped_column(
        enum_type(AssetKind, "asset_kind"), nullable=False, server_default="other"
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    uploaded_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class AIGeneration(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "ai_generations"
    __table_args__ = (
        universe_fk_constraint(),
        UniqueConstraint("id", "universe_id"),
        Index(
            "ix_ai_generations_universe_created", "universe_id", text("created_at DESC")
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    universe_id: Mapped[UUID] = mapped_column(nullable=False)
    requested_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    kind: Mapped[AIGenerationKind] = mapped_column(
        enum_type(AIGenerationKind, "ai_generation_kind"), nullable=False
    )
    instruction: Mapped[str | None] = mapped_column(Text, nullable=True)
    input: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    source_context: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[AIGenerationStatus] = mapped_column(
        enum_type(AIGenerationStatus, "ai_generation_status"), nullable=False
    )
    output_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    parsed_output: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    validation_issues: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class AISuggestion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_suggestions"
    __table_args__ = (
        universe_fk_constraint(),
        ForeignKeyConstraint(
            ["generation_id", "universe_id"],
            ["ai_generations.id", "ai_generations.universe_id"],
            ondelete="CASCADE",
        ),
        Index(
            "ix_ai_suggestions_universe_status",
            "universe_id",
            "status",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    universe_id: Mapped[UUID] = mapped_column(nullable=False)
    generation_id: Mapped[UUID] = mapped_column(nullable=False)
    kind: Mapped[AISuggestionKind] = mapped_column(
        enum_type(AISuggestionKind, "ai_suggestion_kind"), nullable=False
    )
    temp_key: Mapped[str | None] = mapped_column(String(40), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    edited_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    base_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[AISuggestionStatus] = mapped_column(
        enum_type(AISuggestionStatus, "ai_suggestion_status"),
        nullable=False,
        server_default="pending",
    )
    rationale: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    review_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    result_entity_id: Mapped[UUID | None] = mapped_column(nullable=True)
    result_relationship_id: Mapped[UUID | None] = mapped_column(nullable=True)
    result_version_id: Mapped[UUID | None] = mapped_column(nullable=True)
