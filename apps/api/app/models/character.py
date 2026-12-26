"""Character Intelligence tables. The character itself is a UniverseEntity row."""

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
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.architect import universe_fk_constraint
from app.models.enums import (
    AbilityStatus,
    ArcKind,
    CanonStatus,
    EntityOrigin,
    FindingSeverity,
    FindingStatus,
    GoalStatus,
    MemoryCategory,
    ReferenceSlot,
    StateKind,
    TruthStatus,
    VariantKind,
    VersionOperation,
    VersionSource,
    enum_type,
)

EMPTY_OBJECT = text("'{}'::jsonb")
EMPTY_LIST = text("'[]'::jsonb")


def entity_fk(column: str, ondelete: str = "CASCADE") -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        [column, "universe_id"],
        ["universe_entities.id", "universe_entities.universe_id"],
        ondelete=ondelete,
    )


class UniverseScopedMixin:
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    universe_id: Mapped[UUID] = mapped_column(nullable=False)


class CharacterScopedMixin(UniverseScopedMixin):
    character_id: Mapped[UUID] = mapped_column(nullable=False)


class EditableMixin:
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("1")
    )
    origin: Mapped[EntityOrigin] = mapped_column(
        enum_type(EntityOrigin, "entity_origin"),
        nullable=False,
        server_default="manual",
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    @declared_attr
    def created_by_user_id(cls) -> Mapped[UUID | None]:
        return mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class CharacterProfile(CharacterScopedMixin, TimestampMixin, Base):
    __tablename__ = "character_profiles"
    __table_args__ = (universe_fk_constraint(), entity_fk("character_id"))

    character_id: Mapped[UUID] = mapped_column(primary_key=True)
    identity: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    personality: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    dimensions: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    psychology: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    purpose: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    appearance: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    voice: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("1")
    )


class CharacterVersion(UUIDPrimaryKeyMixin, CharacterScopedMixin, Base):
    __tablename__ = "character_versions"
    __table_args__ = (
        universe_fk_constraint(),
        entity_fk("character_id"),
        UniqueConstraint("character_id", "version"),
    )

    version: Mapped[int] = mapped_column(Integer, nullable=False)
    operation: Mapped[VersionOperation] = mapped_column(
        enum_type(VersionOperation, "version_operation"), nullable=False
    )
    source: Mapped[VersionSource] = mapped_column(
        enum_type(VersionSource, "version_source"),
        nullable=False,
        server_default="manual",
    )
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    changed_sections: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_LIST
    )
    actor_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CharacterMemory(
    UUIDPrimaryKeyMixin, CharacterScopedMixin, EditableMixin, TimestampMixin, Base
):
    __tablename__ = "character_memories"
    __table_args__ = (
        universe_fk_constraint(),
        entity_fk("character_id"),
        Index("ix_character_memories_character", "character_id", "sort_key"),
    )

    title: Mapped[str] = mapped_column(String(160), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[MemoryCategory] = mapped_column(
        enum_type(MemoryCategory, "memory_category"), nullable=False
    )
    truth_status: Mapped[TruthStatus] = mapped_column(
        enum_type(TruthStatus, "truth_status"),
        nullable=False,
        server_default="unverified",
    )
    actual_truth: Mapped[str | None] = mapped_column(Text, nullable=True)
    emotional_impact: Mapped[str | None] = mapped_column(String(300), nullable=True)
    sort_key: Mapped[float | None] = mapped_column(Numeric(24, 6), nullable=True)
    display_date: Mapped[str | None] = mapped_column(String(120), nullable=True)
    event_entity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("universe_entities.id", ondelete="SET NULL"), nullable=True
    )
    location_entity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("universe_entities.id", ondelete="SET NULL"), nullable=True
    )


class CharacterAbility(
    UUIDPrimaryKeyMixin, CharacterScopedMixin, EditableMixin, TimestampMixin, Base
):
    __tablename__ = "character_abilities"
    __table_args__ = (
        universe_fk_constraint(),
        entity_fk("character_id"),
        Index("ix_character_abilities_character", "character_id"),
    )

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    limits: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[AbilityStatus] = mapped_column(
        enum_type(AbilityStatus, "ability_status"), nullable=False, server_default="has"
    )
    system_entity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("universe_entities.id", ondelete="SET NULL"), nullable=True
    )


class CharacterGoal(
    UUIDPrimaryKeyMixin, CharacterScopedMixin, EditableMixin, TimestampMixin, Base
):
    __tablename__ = "character_goals"
    __table_args__ = (
        universe_fk_constraint(),
        entity_fk("character_id"),
        Index("ix_character_goals_character", "character_id"),
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    motivation: Mapped[str | None] = mapped_column(Text, nullable=True)
    stakes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[GoalStatus] = mapped_column(
        enum_type(GoalStatus, "goal_status"), nullable=False, server_default="active"
    )


class CharacterVisualReference(
    UUIDPrimaryKeyMixin, CharacterScopedMixin, EditableMixin, TimestampMixin, Base
):
    __tablename__ = "character_visual_references"
    __table_args__ = (
        universe_fk_constraint(),
        entity_fk("character_id"),
        Index("ix_character_visual_references_character", "character_id", "slot"),
        Index(
            "uq_character_visual_references_primary",
            "character_id",
            unique=True,
            postgresql_where=text(
                "slot = 'primary' AND approved AND deleted_at IS NULL"
            ),
        ),
    )

    asset_id: Mapped[UUID] = mapped_column(
        ForeignKey("universe_assets.id", ondelete="CASCADE"), nullable=False
    )
    slot: Mapped[ReferenceSlot] = mapped_column(
        enum_type(ReferenceSlot, "reference_slot"), nullable=False
    )
    look_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    generation_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    generation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("ai_generations.id", ondelete="SET NULL"), nullable=True
    )


class CharacterPerspective(
    UUIDPrimaryKeyMixin, CharacterScopedMixin, TimestampMixin, Base
):
    """How one participant privately sees a relationship; one row per side."""

    __tablename__ = "character_perspectives"
    __table_args__ = (
        universe_fk_constraint(),
        entity_fk("character_id"),
        UniqueConstraint("relationship_id", "character_id"),
        CheckConstraint("trust IS NULL OR trust BETWEEN 0 AND 100", name="trust_range"),
    )

    relationship_id: Mapped[UUID] = mapped_column(
        ForeignKey("entity_relationships.id", ondelete="CASCADE"), nullable=False
    )
    perceived_as: Mapped[str | None] = mapped_column(String(120), nullable=True)
    trust: Mapped[int | None] = mapped_column(Integer, nullable=True)
    feelings: Mapped[str | None] = mapped_column(Text, nullable=True)
    hidden_truth: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("1")
    )


class CharacterRelationshipEvent(
    UUIDPrimaryKeyMixin, UniverseScopedMixin, EditableMixin, TimestampMixin, Base
):
    """Relationship progression: conflicts, shared memories, status changes."""

    __tablename__ = "character_relationship_events"
    __table_args__ = (
        universe_fk_constraint(),
        Index(
            "ix_character_relationship_events_relationship",
            "relationship_id",
            "sort_key",
        ),
    )

    relationship_id: Mapped[UUID] = mapped_column(
        ForeignKey("entity_relationships.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_after: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_secret: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    sort_key: Mapped[float | None] = mapped_column(Numeric(24, 6), nullable=True)
    display_date: Mapped[str | None] = mapped_column(String(120), nullable=True)


class CharacterArc(
    UUIDPrimaryKeyMixin, CharacterScopedMixin, EditableMixin, TimestampMixin, Base
):
    __tablename__ = "character_arcs"
    __table_args__ = (
        universe_fk_constraint(),
        entity_fk("character_id"),
        UniqueConstraint("id", "character_id"),
        Index("ix_character_arcs_character", "character_id"),
    )

    title: Mapped[str] = mapped_column(String(160), nullable=False)
    kind: Mapped[ArcKind] = mapped_column(
        enum_type(ArcKind, "arc_kind"), nullable=False
    )
    custom_kind: Mapped[str | None] = mapped_column(String(80), nullable=True)
    premise: Mapped[str | None] = mapped_column(Text, nullable=True)
    canon_status: Mapped[CanonStatus] = mapped_column(
        enum_type(CanonStatus, "canon_status"), nullable=False, server_default="draft"
    )


class CharacterState(
    UUIDPrimaryKeyMixin, CharacterScopedMixin, EditableMixin, TimestampMixin, Base
):
    __tablename__ = "character_states"
    __table_args__ = (
        universe_fk_constraint(),
        entity_fk("character_id"),
        ForeignKeyConstraint(
            ["arc_id", "character_id"],
            ["character_arcs.id", "character_arcs.character_id"],
            ondelete="CASCADE",
        ),
        Index("ix_character_states_arc", "arc_id", "position"),
    )

    arc_id: Mapped[UUID] = mapped_column(nullable=False)
    kind: Mapped[StateKind] = mapped_column(
        enum_type(StateKind, "state_kind"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    inner_state: Mapped[str | None] = mapped_column(Text, nullable=True)
    outer_state: Mapped[str | None] = mapped_column(Text, nullable=True)
    story_label: Mapped[str | None] = mapped_column(String(160), nullable=True)
    chapter_label: Mapped[str | None] = mapped_column(String(160), nullable=True)
    sort_key: Mapped[float | None] = mapped_column(Numeric(24, 6), nullable=True)
    event_entity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("universe_entities.id", ondelete="SET NULL"), nullable=True
    )
    profile_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )


class CharacterVariant(UniverseScopedMixin, TimestampMixin, Base):
    """Links an independent variant character to the original it diverged from."""

    __tablename__ = "character_variants"
    __table_args__ = (
        universe_fk_constraint(),
        entity_fk("variant_character_id"),
        entity_fk("original_character_id"),
        CheckConstraint(
            "variant_character_id <> original_character_id", name="not_self"
        ),
        Index("ix_character_variants_original", "original_character_id"),
    )

    variant_character_id: Mapped[UUID] = mapped_column(primary_key=True)
    original_character_id: Mapped[UUID] = mapped_column(nullable=False)
    kind: Mapped[VariantKind] = mapped_column(
        enum_type(VariantKind, "variant_kind"), nullable=False
    )
    divergence: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_version: Mapped[int] = mapped_column(Integer, nullable=False)


class CharacterDialogueSample(
    UUIDPrimaryKeyMixin, CharacterScopedMixin, EditableMixin, TimestampMixin, Base
):
    __tablename__ = "character_dialogue_samples"
    __table_args__ = (
        universe_fk_constraint(),
        entity_fk("character_id"),
        Index("ix_character_dialogue_samples_character", "character_id"),
    )

    context: Mapped[str | None] = mapped_column(String(300), nullable=True)
    line: Mapped[str] = mapped_column(Text, nullable=False)
    approved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    generation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("ai_generations.id", ondelete="SET NULL"), nullable=True
    )


class CharacterInteraction(
    UUIDPrimaryKeyMixin, UniverseScopedMixin, EditableMixin, TimestampMixin, Base
):
    """A simulated scene. Never canon until approved."""

    __tablename__ = "character_interactions"
    __table_args__ = (
        universe_fk_constraint(),
        Index(
            "ix_character_interactions_universe",
            "universe_id",
            text("created_at DESC"),
        ),
    )

    scenario: Mapped[str] = mapped_column(Text, nullable=False)
    settings: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    participants: Mapped[list[Any]] = mapped_column(JSONB, nullable=False)
    transcript: Mapped[list[Any]] = mapped_column(JSONB, nullable=False)
    outcome: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    generation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("ai_generations.id", ondelete="SET NULL"), nullable=True
    )


class CharacterConsistencyReport(UUIDPrimaryKeyMixin, CharacterScopedMixin, Base):
    __tablename__ = "character_consistency_reports"
    __table_args__ = (
        universe_fk_constraint(),
        entity_fk("character_id"),
        Index(
            "ix_character_consistency_reports_character",
            "character_id",
            text("created_at DESC"),
        ),
    )

    source_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    profile_version: Mapped[int] = mapped_column(Integer, nullable=False)
    generation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("ai_generations.id", ondelete="SET NULL"), nullable=True
    )
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CharacterConsistencyFinding(
    UUIDPrimaryKeyMixin, UniverseScopedMixin, TimestampMixin, Base
):
    __tablename__ = "character_consistency_findings"
    __table_args__ = (
        universe_fk_constraint(),
        Index("ix_character_consistency_findings_report", "report_id"),
    )

    report_id: Mapped[UUID] = mapped_column(
        ForeignKey("character_consistency_reports.id", ondelete="CASCADE"),
        nullable=False,
    )
    area: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[FindingSeverity] = mapped_column(
        enum_type(FindingSeverity, "finding_severity"), nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_LIST
    )
    explanations: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_LIST
    )
    correction: Mapped[str | None] = mapped_column(Text, nullable=True)
    proposed_change: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[FindingStatus] = mapped_column(
        enum_type(FindingStatus, "finding_status"),
        nullable=False,
        server_default="open",
    )
    resolution_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    resolved_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
