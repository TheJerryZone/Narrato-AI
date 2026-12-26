"""Phase 04 Character Intelligence

Revision ID: phase04_character_intelligence
Revises: phase03_universe_architect
Create Date: 2026-12-26 09:13:27.994079
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "phase04_character_intelligence"
down_revision: str | None = "phase03_universe_architect"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "character_abilities",
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("limits", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "has",
                "cannot",
                "latent",
                "lost",
                name="ability_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="has",
            nullable=False,
        ),
        sa.Column("system_entity_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("character_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "origin",
            sa.Enum(
                "manual",
                "ai",
                "import",
                name="entity_origin",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="manual",
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f("fk_character_abilities_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_character_abilities_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_abilities_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["system_entity_id"],
            ["universe_entities.id"],
            name=op.f("fk_character_abilities_system_entity_id_universe_entities"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_abilities_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_abilities")),
    )
    op.create_index(
        "ix_character_abilities_character",
        "character_abilities",
        ["character_id"],
        unique=False,
    )
    op.create_table(
        "character_arcs",
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "heros_journey",
                "redemption",
                "corruption",
                "tragedy",
                "revenge",
                "coming_of_age",
                "transformation",
                "breakdown",
                "custom",
                name="arc_kind",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("custom_kind", sa.String(length=80), nullable=True),
        sa.Column("premise", sa.Text(), nullable=True),
        sa.Column(
            "canon_status",
            sa.Enum(
                "draft",
                "canon",
                "retconned",
                name="canon_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="draft",
            nullable=False,
        ),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("character_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "origin",
            sa.Enum(
                "manual",
                "ai",
                "import",
                name="entity_origin",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="manual",
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f("fk_character_arcs_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_character_arcs_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_arcs_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_arcs_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_arcs")),
        sa.UniqueConstraint("id", "character_id", name=op.f("uq_character_arcs_id")),
    )
    op.create_index(
        "ix_character_arcs_character", "character_arcs", ["character_id"], unique=False
    )
    op.create_table(
        "character_consistency_reports",
        sa.Column("source_title", sa.String(length=200), nullable=True),
        sa.Column("source_text", sa.Text(), nullable=True),
        sa.Column("profile_version", sa.Integer(), nullable=False),
        sa.Column("generation_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("character_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f(
                "fk_character_consistency_reports_character_id_universe_entities"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_character_consistency_reports_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["generation_id"],
            ["ai_generations.id"],
            name=op.f("fk_character_consistency_reports_generation_id_ai_generations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_consistency_reports_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_consistency_reports_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_consistency_reports")),
    )
    op.create_index(
        "ix_character_consistency_reports_character",
        "character_consistency_reports",
        ["character_id", sa.literal_column("created_at DESC")],
        unique=False,
    )
    op.create_table(
        "character_dialogue_samples",
        sa.Column("context", sa.String(length=300), nullable=True),
        sa.Column("line", sa.Text(), nullable=False),
        sa.Column(
            "approved", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("generation_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("character_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "origin",
            sa.Enum(
                "manual",
                "ai",
                "import",
                name="entity_origin",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="manual",
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f("fk_character_dialogue_samples_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_character_dialogue_samples_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["generation_id"],
            ["ai_generations.id"],
            name=op.f("fk_character_dialogue_samples_generation_id_ai_generations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_dialogue_samples_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_dialogue_samples_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_dialogue_samples")),
    )
    op.create_index(
        "ix_character_dialogue_samples_character",
        "character_dialogue_samples",
        ["character_id"],
        unique=False,
    )
    op.create_table(
        "character_goals",
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("motivation", sa.Text(), nullable=True),
        sa.Column("stakes", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "active",
                "achieved",
                "abandoned",
                "failed",
                name="goal_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="active",
            nullable=False,
        ),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("character_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "origin",
            sa.Enum(
                "manual",
                "ai",
                "import",
                name="entity_origin",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="manual",
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f("fk_character_goals_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_character_goals_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_goals_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_goals_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_goals")),
    )
    op.create_index(
        "ix_character_goals_character",
        "character_goals",
        ["character_id"],
        unique=False,
    )
    op.create_table(
        "character_interactions",
        sa.Column("scenario", sa.Text(), nullable=False),
        sa.Column(
            "settings",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "participants", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column(
            "transcript", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("outcome", sa.Text(), nullable=True),
        sa.Column(
            "approved", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("generation_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "origin",
            sa.Enum(
                "manual",
                "ai",
                "import",
                name="entity_origin",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="manual",
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_character_interactions_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["generation_id"],
            ["ai_generations.id"],
            name=op.f("fk_character_interactions_generation_id_ai_generations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_interactions_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_interactions_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_interactions")),
    )
    op.create_index(
        "ix_character_interactions_universe",
        "character_interactions",
        ["universe_id", sa.literal_column("created_at DESC")],
        unique=False,
    )
    op.create_table(
        "character_memories",
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "category",
            sa.Enum(
                "childhood",
                "family",
                "relationship",
                "life_event",
                "defining_experience",
                "achievement",
                "failure",
                "secret",
                "promise",
                "unresolved_conflict",
                "conversation",
                "turning_point",
                name="memory_category",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "truth_status",
            sa.Enum(
                "canon",
                "belief",
                "false_memory",
                "secret",
                "ai_suggestion",
                "unverified",
                name="truth_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="unverified",
            nullable=False,
        ),
        sa.Column("actual_truth", sa.Text(), nullable=True),
        sa.Column("emotional_impact", sa.String(length=300), nullable=True),
        sa.Column("sort_key", sa.Numeric(precision=24, scale=6), nullable=True),
        sa.Column("display_date", sa.String(length=120), nullable=True),
        sa.Column("event_entity_id", sa.Uuid(), nullable=True),
        sa.Column("location_entity_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("character_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "origin",
            sa.Enum(
                "manual",
                "ai",
                "import",
                name="entity_origin",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="manual",
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f("fk_character_memories_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_character_memories_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["event_entity_id"],
            ["universe_entities.id"],
            name=op.f("fk_character_memories_event_entity_id_universe_entities"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["location_entity_id"],
            ["universe_entities.id"],
            name=op.f("fk_character_memories_location_entity_id_universe_entities"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_memories_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_memories_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_memories")),
    )
    op.create_index(
        "ix_character_memories_character",
        "character_memories",
        ["character_id", "sort_key"],
        unique=False,
    )
    op.create_table(
        "character_profiles",
        sa.Column("character_id", sa.Uuid(), nullable=False),
        sa.Column(
            "identity",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "personality",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "dimensions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "psychology",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "purpose",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "appearance",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "voice",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f("fk_character_profiles_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_profiles_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_profiles_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("character_id", name=op.f("pk_character_profiles")),
    )
    op.create_table(
        "character_variants",
        sa.Column("variant_character_id", sa.Uuid(), nullable=False),
        sa.Column("original_character_id", sa.Uuid(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "alternate_universe",
                "future",
                "younger",
                "corrupted",
                "alternate_personality",
                "visual",
                "custom",
                name="variant_kind",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("divergence", sa.Text(), nullable=True),
        sa.Column("original_version", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "variant_character_id <> original_character_id",
            name=op.f("ck_character_variants_not_self"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_variants_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["original_character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f("fk_character_variants_original_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_variants_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["variant_character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f("fk_character_variants_variant_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "variant_character_id", name=op.f("pk_character_variants")
        ),
    )
    op.create_index(
        "ix_character_variants_original",
        "character_variants",
        ["original_character_id"],
        unique=False,
    )
    op.create_table(
        "character_versions",
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "operation",
            sa.Enum(
                "create",
                "update",
                "delete",
                "restore",
                "revert",
                name="version_operation",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "source",
            sa.Enum(
                "manual",
                "ai_suggestion",
                "import",
                name="version_source",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="manual",
            nullable=False,
        ),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "changed_sections",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("character_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_character_versions_actor_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f("fk_character_versions_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_versions_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_versions_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_versions")),
        sa.UniqueConstraint(
            "character_id", "version", name=op.f("uq_character_versions_character_id")
        ),
    )
    op.create_table(
        "character_consistency_findings",
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("area", sa.String(length=40), nullable=False),
        sa.Column(
            "severity",
            sa.Enum(
                "low",
                "medium",
                "high",
                name="finding_severity",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column(
            "evidence",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "explanations",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("correction", sa.Text(), nullable=True),
        sa.Column(
            "proposed_change",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "open",
                "accepted",
                "dismissed",
                "intentional",
                name="finding_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="open",
            nullable=False,
        ),
        sa.Column("resolution_note", sa.String(length=500), nullable=True),
        sa.Column("resolved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f(
                "fk_character_consistency_findings_organization_id_organizations"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["character_consistency_reports.id"],
            name=op.f(
                "fk_character_consistency_findings_report_id_character_consistency_reports"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by_user_id"],
            ["users.id"],
            name=op.f("fk_character_consistency_findings_resolved_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_consistency_findings_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_consistency_findings")),
    )
    op.create_index(
        "ix_character_consistency_findings_report",
        "character_consistency_findings",
        ["report_id"],
        unique=False,
    )
    op.create_table(
        "character_perspectives",
        sa.Column("relationship_id", sa.Uuid(), nullable=False),
        sa.Column("perceived_as", sa.String(length=120), nullable=True),
        sa.Column("trust", sa.Integer(), nullable=True),
        sa.Column("feelings", sa.Text(), nullable=True),
        sa.Column("hidden_truth", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("character_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "trust IS NULL OR trust BETWEEN 0 AND 100",
            name=op.f("ck_character_perspectives_trust_range"),
        ),
        sa.ForeignKeyConstraint(
            ["character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f("fk_character_perspectives_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_perspectives_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["relationship_id"],
            ["entity_relationships.id"],
            name=op.f("fk_character_perspectives_relationship_id_entity_relationships"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_perspectives_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_perspectives")),
        sa.UniqueConstraint(
            "relationship_id",
            "character_id",
            name=op.f("uq_character_perspectives_relationship_id"),
        ),
    )
    op.create_table(
        "character_relationship_events",
        sa.Column("relationship_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status_after", sa.String(length=120), nullable=True),
        sa.Column(
            "is_secret", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("sort_key", sa.Numeric(precision=24, scale=6), nullable=True),
        sa.Column("display_date", sa.String(length=120), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "origin",
            sa.Enum(
                "manual",
                "ai",
                "import",
                name="entity_origin",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="manual",
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_character_relationship_events_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_relationship_events_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["relationship_id"],
            ["entity_relationships.id"],
            name=op.f(
                "fk_character_relationship_events_relationship_id_entity_relationships"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_relationship_events_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_relationship_events")),
    )
    op.create_index(
        "ix_character_relationship_events_relationship",
        "character_relationship_events",
        ["relationship_id", "sort_key"],
        unique=False,
    )
    op.create_table(
        "character_states",
        sa.Column("arc_id", sa.Uuid(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "origin",
                "beginning",
                "turning_point",
                "internal_change",
                "external_change",
                "moral_change",
                "relationship_change",
                "decision",
                "final",
                name="state_kind",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("inner_state", sa.Text(), nullable=True),
        sa.Column("outer_state", sa.Text(), nullable=True),
        sa.Column("story_label", sa.String(length=160), nullable=True),
        sa.Column("chapter_label", sa.String(length=160), nullable=True),
        sa.Column("sort_key", sa.Numeric(precision=24, scale=6), nullable=True),
        sa.Column("event_entity_id", sa.Uuid(), nullable=True),
        sa.Column(
            "profile_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("character_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "origin",
            sa.Enum(
                "manual",
                "ai",
                "import",
                name="entity_origin",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="manual",
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["arc_id", "character_id"],
            ["character_arcs.id", "character_arcs.character_id"],
            name=op.f("fk_character_states_arc_id_character_arcs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f("fk_character_states_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_character_states_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["event_entity_id"],
            ["universe_entities.id"],
            name=op.f("fk_character_states_event_entity_id_universe_entities"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_states_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_states_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_states")),
    )
    op.create_index(
        "ix_character_states_arc",
        "character_states",
        ["arc_id", "position"],
        unique=False,
    )
    op.create_table(
        "character_visual_references",
        sa.Column("asset_id", sa.Uuid(), nullable=False),
        sa.Column(
            "slot",
            sa.Enum(
                "primary",
                "face",
                "full_body",
                "outfit",
                "expression",
                "alternate",
                name="reference_slot",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("look_label", sa.String(length=120), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("generation_instructions", sa.Text(), nullable=True),
        sa.Column(
            "approved", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("generation_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("character_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "origin",
            sa.Enum(
                "manual",
                "ai",
                "import",
                name="entity_origin",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="manual",
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["asset_id"],
            ["universe_assets.id"],
            name=op.f("fk_character_visual_references_asset_id_universe_assets"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["character_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            name=op.f("fk_character_visual_references_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_character_visual_references_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["generation_id"],
            ["ai_generations.id"],
            name=op.f("fk_character_visual_references_generation_id_ai_generations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_character_visual_references_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_visual_references_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_visual_references")),
    )
    op.create_index(
        "ix_character_visual_references_character",
        "character_visual_references",
        ["character_id", "slot"],
        unique=False,
    )
    op.create_index(
        "uq_character_visual_references_primary",
        "character_visual_references",
        ["character_id"],
        unique=True,
        postgresql_where=sa.text(
            "slot = 'primary' AND approved AND deleted_at IS NULL"
        ),
    )
    op.drop_constraint(
        op.f("ck_ai_generations_ai_generation_kind"), "ai_generations", type_="check"
    )
    op.alter_column(
        "ai_generations", "kind", type_=sa.String(length=20), existing_nullable=False
    )
    op.create_check_constraint(
        op.f("ck_ai_generations_ai_generation_kind"),
        "ai_generations",
        "kind IN ('concept','world','geography','civilizations','history','rules','environment','relationships','consistency','question','character_profile','character_backstory','character_visual','character_image','character_relations','character_arc','character_dialogue','character_simulation','character_guardian','character_question')",
    )
    op.drop_constraint(
        op.f("ck_ai_suggestions_ai_suggestion_kind"), "ai_suggestions", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_ai_suggestions_ai_suggestion_kind"),
        "ai_suggestions",
        "kind IN ('create_entity','update_entity','update_settings','create_relationship','update_profile','create_memory','create_arc')",
    )


def downgrade() -> None:
    op.execute("DELETE FROM ai_generations WHERE kind LIKE 'character\\_%'")
    op.execute(
        "DELETE FROM ai_suggestions WHERE kind IN ('update_profile','create_memory','create_arc')"
    )
    op.drop_constraint(
        op.f("ck_ai_generations_ai_generation_kind"), "ai_generations", type_="check"
    )
    op.alter_column(
        "ai_generations", "kind", type_=sa.String(length=13), existing_nullable=False
    )
    op.create_check_constraint(
        op.f("ck_ai_generations_ai_generation_kind"),
        "ai_generations",
        "kind IN ('concept','world','geography','civilizations','history','rules','environment','relationships','consistency','question')",
    )
    op.drop_constraint(
        op.f("ck_ai_suggestions_ai_suggestion_kind"), "ai_suggestions", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_ai_suggestions_ai_suggestion_kind"),
        "ai_suggestions",
        "kind IN ('create_entity','update_entity','update_settings','create_relationship')",
    )
    op.drop_index(
        "uq_character_visual_references_primary",
        table_name="character_visual_references",
        postgresql_where=sa.text(
            "slot = 'primary' AND approved AND deleted_at IS NULL"
        ),
    )
    op.drop_index(
        "ix_character_visual_references_character",
        table_name="character_visual_references",
    )
    op.drop_table("character_visual_references")
    op.drop_index("ix_character_states_arc", table_name="character_states")
    op.drop_table("character_states")
    op.drop_index(
        "ix_character_relationship_events_relationship",
        table_name="character_relationship_events",
    )
    op.drop_table("character_relationship_events")
    op.drop_table("character_perspectives")
    op.drop_index(
        "ix_character_consistency_findings_report",
        table_name="character_consistency_findings",
    )
    op.drop_table("character_consistency_findings")
    op.drop_table("character_versions")
    op.drop_index("ix_character_variants_original", table_name="character_variants")
    op.drop_table("character_variants")
    op.drop_table("character_profiles")
    op.drop_index("ix_character_memories_character", table_name="character_memories")
    op.drop_table("character_memories")
    op.drop_index(
        "ix_character_interactions_universe", table_name="character_interactions"
    )
    op.drop_table("character_interactions")
    op.drop_index("ix_character_goals_character", table_name="character_goals")
    op.drop_table("character_goals")
    op.drop_index(
        "ix_character_dialogue_samples_character",
        table_name="character_dialogue_samples",
    )
    op.drop_table("character_dialogue_samples")
    op.drop_index(
        "ix_character_consistency_reports_character",
        table_name="character_consistency_reports",
    )
    op.drop_table("character_consistency_reports")
    op.drop_index("ix_character_arcs_character", table_name="character_arcs")
    op.drop_table("character_arcs")
    op.drop_index("ix_character_abilities_character", table_name="character_abilities")
    op.drop_table("character_abilities")
