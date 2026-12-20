"""Phase 03 Universe Architect: settings, entities, relationships, versions, atlas, assets, AI.

Revision ID: phase03_universe_architect
Revises: phase02_identity_orgs
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "phase03_universe_architect"
down_revision: str | None = "phase02_identity_orgs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOW = sa.func.now()
TSZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.add_column(
        "universes", sa.Column("tagline", sa.String(length=200), nullable=True)
    )
    op.add_column(
        "universes", sa.Column("custom_genre", sa.String(length=80), nullable=True)
    )
    op.create_unique_constraint(
        "uq_universes_id", "universes", ["id", "organization_id"]
    )
    op.execute("ALTER TABLE universes DROP CONSTRAINT ck_universes_universe_genre")
    op.alter_column("universes", "genre", type_=sa.String(length=16))
    op.create_check_constraint(
        "universe_genre",
        "universes",
        "genre IN ('fantasy','science_fiction','action','adventure','drama','romance','mystery','thriller','horror','comedy','slice_of_life','historical','dark_fantasy','cyberpunk','post_apocalyptic','anime_manga','superhero','hybrid','supernatural','sports','other')",
    )

    op.create_table(
        "universe_settings",
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("core_concept", sa.Text(), nullable=True),
        sa.Column("subgenres", postgresql.JSONB(), nullable=True),
        sa.Column("narrative_tone", sa.String(length=120), nullable=True),
        sa.Column("intended_audience", sa.String(length=120), nullable=True),
        sa.Column("inspiration_notes", sa.Text(), nullable=True),
        sa.Column("world_configuration", sa.String(length=19), nullable=True),
        sa.Column("world_configuration_notes", sa.Text(), nullable=True),
        sa.Column("differentiator", sa.Text(), nullable=True),
        sa.Column("central_conflict", sa.Text(), nullable=True),
        sa.Column("world_uniqueness", sa.Text(), nullable=True),
        sa.Column("defining_rules", sa.Text(), nullable=True),
        sa.Column("audience_emotion", sa.Text(), nullable=True),
        sa.Column(
            "calendar_name",
            sa.String(length=80),
            server_default="Standard reckoning",
            nullable=False,
        ),
        sa.Column(
            "time_unit_label",
            sa.String(length=40),
            server_default="year",
            nullable=False,
        ),
        sa.Column("epoch_label", sa.String(length=80), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", TSZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TSZ, server_default=NOW, nullable=False),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("universe_id"),
        sa.CheckConstraint(
            "world_configuration IS NULL OR world_configuration IN ('single_planet','multiple_planets','multiple_dimensions','galaxy','parallel_realities','abstract','custom')",
            name="world_configuration",
        ),
    )

    op.create_table(
        "universe_entities",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("entity_type", sa.String(length=17), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("summary", sa.String(length=500), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column(
            "attributes",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "canon_status", sa.String(length=9), server_default="draft", nullable=False
        ),
        sa.Column("importance", sa.SmallInteger(), nullable=True),
        sa.Column("sort_key", sa.Numeric(24, 6), nullable=True),
        sa.Column("end_sort_key", sa.Numeric(24, 6), nullable=True),
        sa.Column("display_date", sa.String(length=120), nullable=True),
        sa.Column(
            "origin", sa.String(length=6), server_default="manual", nullable=False
        ),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("deleted_at", TSZ, nullable=True),
        sa.Column("deleted_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("deleted_by_operation_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("created_at", TSZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TSZ, server_default=NOW, nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["parent_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["deleted_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "universe_id"),
        sa.CheckConstraint(
            "entity_type IN ('world','continent','region','location','civilization','culture','language','historical_period','historical_event','rule','magic_system','technology_system','species','ecosystem','resource','phenomenon','character')",
            name="entity_type",
        ),
        sa.CheckConstraint(
            "canon_status IN ('draft','canon','retconned')", name="canon_status"
        ),
        sa.CheckConstraint("origin IN ('manual','ai','import')", name="entity_origin"),
        sa.CheckConstraint(
            "end_sort_key IS NULL OR sort_key IS NULL OR end_sort_key >= sort_key",
            name="sort_range_order",
        ),
    )
    op.create_index(
        "ix_universe_entities_universe_type",
        "universe_entities",
        ["universe_id", "entity_type"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_universe_entities_parent", "universe_entities", ["universe_id", "parent_id"]
    )
    op.create_index(
        "ix_universe_entities_chronology",
        "universe_entities",
        ["universe_id", "sort_key"],
        postgresql_where=sa.text(
            "entity_type IN ('historical_event','historical_period') AND deleted_at IS NULL"
        ),
    )
    op.execute(
        "CREATE INDEX ix_universe_entities_text ON universe_entities USING gin "
        "(to_tsvector('simple', name || ' ' || coalesce(summary, '')))"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_universe_entities_name ON universe_entities "
        "(universe_id, entity_type, coalesce(parent_id, '00000000-0000-0000-0000-000000000000'::uuid), lower(name)) "
        "WHERE deleted_at IS NULL"
    )

    op.create_table(
        "entity_relationships",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("source_entity_id", sa.Uuid(), nullable=False),
        sa.Column("target_entity_id", sa.Uuid(), nullable=False),
        sa.Column("relationship_type", sa.String(length=40), nullable=False),
        sa.Column("label", sa.String(length=80), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "is_directional",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("intensity", sa.SmallInteger(), nullable=True),
        sa.Column(
            "canon_status", sa.String(length=9), server_default="draft", nullable=False
        ),
        sa.Column("valid_from_sort_key", sa.Numeric(24, 6), nullable=True),
        sa.Column("valid_to_sort_key", sa.Numeric(24, 6), nullable=True),
        sa.Column(
            "origin", sa.String(length=6), server_default="manual", nullable=False
        ),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("deleted_at", TSZ, nullable=True),
        sa.Column("deleted_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("deleted_by_operation_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("created_at", TSZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TSZ, server_default=NOW, nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_entity_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["target_entity_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["deleted_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("source_entity_id <> target_entity_id", name="no_self_link"),
        sa.CheckConstraint(
            "canon_status IN ('draft','canon','retconned')", name="canon_status"
        ),
    )
    op.create_index(
        "ix_entity_relationships_source",
        "entity_relationships",
        ["universe_id", "source_entity_id"],
    )
    op.create_index(
        "ix_entity_relationships_target",
        "entity_relationships",
        ["universe_id", "target_entity_id"],
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_entity_relationships_key ON entity_relationships "
        "(universe_id, source_entity_id, target_entity_id, relationship_type, coalesce(lower(label), '')) "
        "WHERE deleted_at IS NULL"
    )

    op.create_table(
        "universe_versions",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=True),
        sa.Column("relationship_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("operation", sa.String(length=7), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(), nullable=False),
        sa.Column(
            "changed_fields",
            postgresql.JSONB(),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "source", sa.String(length=13), server_default="manual", nullable=False
        ),
        sa.Column("suggestion_id", sa.Uuid(), nullable=True),
        sa.Column("operation_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("created_at", TSZ, server_default=NOW, nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["entity_id"], ["universe_entities.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["relationship_id"], ["entity_relationships.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("entity_id", "version"),
        sa.UniqueConstraint("relationship_id", "version"),
        sa.CheckConstraint(
            "num_nonnulls(entity_id, relationship_id) = 1", name="one_subject"
        ),
        sa.CheckConstraint(
            "operation IN ('create','update','delete','restore','revert')",
            name="version_operation",
        ),
        sa.CheckConstraint(
            "source IN ('manual','ai_suggestion','import')", name="version_source"
        ),
    )
    op.create_index(
        "ix_universe_versions_universe_created",
        "universe_versions",
        ["universe_id", sa.text("created_at DESC")],
    )

    op.create_table(
        "atlas_maps",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("world_entity_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column(
            "width", sa.Numeric(12, 3), server_default=sa.text("1000"), nullable=False
        ),
        sa.Column(
            "height", sa.Numeric(12, 3), server_default=sa.text("1000"), nullable=False
        ),
        sa.Column(
            "unit_label", sa.String(length=40), server_default="league", nullable=False
        ),
        sa.Column("background_asset_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("created_at", TSZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TSZ, server_default=NOW, nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["world_entity_id"], ["universe_entities.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("universe_id", "world_entity_id"),
        sa.UniqueConstraint("id", "universe_id"),
        sa.CheckConstraint("width > 0 AND height > 0", name="positive_size"),
    )

    op.create_table(
        "atlas_layers",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("map_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column(
            "kind", sa.String(length=10), server_default="custom", nullable=False
        ),
        sa.Column(
            "color", sa.String(length=7), server_default="#8fb4ff", nullable=False
        ),
        sa.Column(
            "sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "is_visible_default",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("created_at", TSZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TSZ, server_default=NOW, nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["map_id", "universe_id"],
            ["atlas_maps.id", "atlas_maps.universe_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("map_id", "name"),
        sa.UniqueConstraint("id", "map_id"),
        sa.CheckConstraint(
            "kind IN ('political','physical','historical','cultural','custom')",
            name="atlas_layer_kind",
        ),
    )
    op.create_index(
        "ix_atlas_layers_map_order", "atlas_layers", ["map_id", "sort_order"]
    )

    op.create_table(
        "atlas_features",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("map_id", sa.Uuid(), nullable=False),
        sa.Column("layer_id", sa.Uuid(), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.Column("geometry_type", sa.String(length=8), nullable=False),
        sa.Column("coordinates", postgresql.JSONB(), nullable=False),
        sa.Column("label_override", sa.String(length=160), nullable=True),
        sa.Column(
            "style",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("created_at", TSZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TSZ, server_default=NOW, nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["map_id", "universe_id"],
            ["atlas_maps.id", "atlas_maps.universe_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["layer_id", "map_id"],
            ["atlas_layers.id", "atlas_layers.map_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["entity_id", "universe_id"],
            ["universe_entities.id", "universe_entities.universe_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("map_id", "entity_id"),
        sa.CheckConstraint(
            "geometry_type IN ('point','polygon','polyline')",
            name="atlas_geometry_type",
        ),
    )

    op.create_table(
        "universe_assets",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=True),
        sa.Column("kind", sa.String(length=16), server_default="other", nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("deleted_at", TSZ, nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("created_at", TSZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TSZ, server_default=NOW, nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["entity_id"], ["universe_entities.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "kind IN ('reference_art','map_illustration','document','other')",
            name="asset_kind",
        ),
    )
    op.create_index(
        "ix_universe_assets_universe_created",
        "universe_assets",
        ["universe_id", sa.text("created_at DESC")],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "ai_generations",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("kind", sa.String(length=13), nullable=False),
        sa.Column("instruction", sa.Text(), nullable=True),
        sa.Column(
            "input",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "source_context",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("model", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=9), nullable=False),
        sa.Column("output_text", sa.Text(), nullable=True),
        sa.Column("parsed_output", postgresql.JSONB(), nullable=True),
        sa.Column(
            "validation_issues",
            postgresql.JSONB(),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("created_at", TSZ, server_default=NOW, nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "universe_id"),
        sa.CheckConstraint(
            "kind IN ('concept','world','geography','civilizations','history','rules','environment','relationships','consistency','question')",
            name="ai_generation_kind",
        ),
        sa.CheckConstraint(
            "status IN ('succeeded','failed')", name="ai_generation_status"
        ),
    )
    op.create_index(
        "ix_ai_generations_universe_created",
        "ai_generations",
        ["universe_id", sa.text("created_at DESC")],
    )

    op.create_table(
        "ai_suggestions",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("generation_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=19), nullable=False),
        sa.Column("temp_key", sa.String(length=40), nullable=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("edited_payload", postgresql.JSONB(), nullable=True),
        sa.Column("base_version", sa.Integer(), nullable=True),
        sa.Column(
            "status", sa.String(length=10), server_default="pending", nullable=False
        ),
        sa.Column("rationale", sa.String(length=1000), nullable=True),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", TSZ, nullable=True),
        sa.Column("review_note", sa.String(length=500), nullable=True),
        sa.Column("result_entity_id", sa.Uuid(), nullable=True),
        sa.Column("result_relationship_id", sa.Uuid(), nullable=True),
        sa.Column("result_version_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("created_at", TSZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TSZ, server_default=NOW, nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["generation_id", "universe_id"],
            ["ai_generations.id", "ai_generations.universe_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "kind IN ('create_entity','update_entity','update_settings','create_relationship')",
            name="ai_suggestion_kind",
        ),
        sa.CheckConstraint(
            "status IN ('pending','approved','rejected','superseded')",
            name="ai_suggestion_status",
        ),
    )
    op.create_index(
        "ix_ai_suggestions_universe_status", "ai_suggestions", ["universe_id", "status"]
    )


def downgrade() -> None:
    op.drop_table("ai_suggestions")
    op.drop_table("ai_generations")
    op.drop_table("universe_assets")
    op.drop_table("atlas_features")
    op.drop_table("atlas_layers")
    op.drop_table("atlas_maps")
    op.drop_table("universe_versions")
    op.drop_table("entity_relationships")
    op.drop_index("ix_universe_entities_text", table_name="universe_entities")
    op.execute("DROP INDEX IF EXISTS uq_universe_entities_name")
    op.drop_table("universe_entities")
    op.drop_table("universe_settings")
    op.drop_constraint("uq_universes_id", "universes", type_="unique")
    op.execute("ALTER TABLE universes DROP CONSTRAINT ck_universes_universe_genre")
    op.alter_column("universes", "genre", type_=sa.String(length=15))
    op.create_check_constraint(
        "universe_genre",
        "universes",
        "genre IN ('fantasy','science_fiction','action','adventure','drama','romance','mystery','thriller','horror','comedy','slice_of_life','historical','supernatural','sports','other')",
    )
    op.drop_column("universes", "custom_genre")
    op.drop_column("universes", "tagline")
