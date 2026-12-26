"""sound

Revision ID: phase08_sound
Revises: phase07_motion
Create Date: 2026-12-26 21:34:13.236256
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "phase08_sound"
down_revision: str | None = "phase07_motion"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "character_voice_profiles",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("character_id", sa.Uuid(), nullable=True),
        sa.Column("provider", sa.String(), nullable=False),
        sa.Column("voice", sa.String(), nullable=False),
        sa.Column("voice_name", sa.String(), nullable=False),
        sa.Column("language", sa.String(), nullable=False),
        sa.Column("delivery", sa.String(), nullable=False),
        sa.Column("pace", sa.String(), nullable=False),
        sa.Column("pitch", sa.String(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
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
            ["author_id"],
            ["users.id"],
            name=op.f("fk_character_voice_profiles_author_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["universe_entities.id"],
            name=op.f("fk_character_voice_profiles_character_id_universe_entities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_character_voice_profiles_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_voice_profiles")),
        sa.UniqueConstraint(
            "universe_id",
            "character_id",
            name="uq_voice_profile_speaker",
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_table(
        "audio_projects",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("story_id", sa.Uuid(), nullable=True),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("section_id", sa.Uuid(), nullable=True),
        sa.Column("animation_id", sa.Uuid(), nullable=True),
        sa.Column(
            "animation_tracks", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("author_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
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
            ["animation_id"],
            ["animation_projects.id"],
            name=op.f("fk_audio_projects_animation_id_animation_projects"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["users.id"],
            name=op.f("fk_audio_projects_author_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["story_versions.id"],
            name=op.f("fk_audio_projects_source_id_story_versions"),
        ),
        sa.ForeignKeyConstraint(
            ["story_id"],
            ["stories.id"],
            name=op.f("fk_audio_projects_story_id_stories"),
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_audio_projects_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audio_projects")),
    )
    op.create_index(
        "ix_audio_shelf", "audio_projects", ["universe_id", "updated_at"], unique=False
    )
    op.create_table(
        "audio_asset_links",
        sa.Column("asset_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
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
            name=op.f("fk_audio_asset_links_asset_id_universe_assets"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["users.id"],
            name=op.f("fk_audio_asset_links_author_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["audio_projects.id"],
            name=op.f("fk_audio_asset_links_project_id_audio_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audio_asset_links")),
        sa.UniqueConstraint(
            "project_id", "asset_id", name=op.f("uq_audio_asset_links_project_id")
        ),
    )
    op.create_index(
        op.f("ix_audio_asset_links_asset_id"),
        "audio_asset_links",
        ["asset_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_audio_asset_links_project_id"),
        "audio_asset_links",
        ["project_id"],
        unique=False,
    )
    op.create_table(
        "audio_timelines",
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("note", sa.String(), nullable=False),
        sa.Column("mix", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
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
            ["author_id"],
            ["users.id"],
            name=op.f("fk_audio_timelines_author_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["audio_projects.id"],
            name=op.f("fk_audio_timelines_project_id_audio_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audio_timelines")),
        sa.UniqueConstraint(
            "project_id", "version", name=op.f("uq_audio_timelines_project_id")
        ),
    )
    op.create_index(
        op.f("ix_audio_timelines_project_id"),
        "audio_timelines",
        ["project_id"],
        unique=False,
    )
    op.create_table(
        "dialogue_lines",
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("section_id", sa.Uuid(), nullable=True),
        sa.Column("speaker", sa.String(), nullable=False),
        sa.Column("narrator", sa.Boolean(), nullable=False),
        sa.Column("character_id", sa.Uuid(), nullable=True),
        sa.Column("text", sa.String(), nullable=False),
        sa.Column("delivery", sa.String(), nullable=False),
        sa.Column("recording_id", sa.Uuid(), nullable=True),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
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
            ["author_id"],
            ["users.id"],
            name=op.f("fk_dialogue_lines_author_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["universe_entities.id"],
            name=op.f("fk_dialogue_lines_character_id_universe_entities"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["audio_projects.id"],
            name=op.f("fk_dialogue_lines_project_id_audio_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dialogue_lines")),
    )
    op.create_index(
        op.f("ix_dialogue_lines_project_id"),
        "dialogue_lines",
        ["project_id"],
        unique=False,
    )
    op.create_table(
        "voice_recordings",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("line_id", sa.Uuid(), nullable=True),
        sa.Column("character_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("provider", sa.String(), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("voice", sa.String(), nullable=False),
        sa.Column("text", sa.String(), nullable=False),
        sa.Column("style", sa.String(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("run_after", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.String(), nullable=True),
        sa.Column("usage", sa.String(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("processing_ms", sa.Integer(), nullable=True),
        sa.Column("asset_id", sa.Uuid(), nullable=True),
        sa.Column("decided_by", sa.Uuid(), nullable=True),
        sa.Column("author_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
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
            name=op.f("fk_voice_recordings_asset_id_universe_assets"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["users.id"],
            name=op.f("fk_voice_recordings_author_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["universe_entities.id"],
            name=op.f("fk_voice_recordings_character_id_universe_entities"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["decided_by"],
            ["users.id"],
            name=op.f("fk_voice_recordings_decided_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["line_id"],
            ["dialogue_lines.id"],
            name=op.f("fk_voice_recordings_line_id_dialogue_lines"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_voice_recordings_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_voice_recordings")),
    )
    op.create_index(
        "ix_voice_queue", "voice_recordings", ["status", "created_at"], unique=False
    )
    op.create_index(
        op.f("ix_voice_recordings_line_id"),
        "voice_recordings",
        ["line_id"],
        unique=False,
    )
    op.create_foreign_key(
        op.f("fk_dialogue_lines_recording_id_voice_recordings"),
        "dialogue_lines",
        "voice_recordings",
        ["recording_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.drop_constraint(
        op.f("ck_universe_assets_asset_kind"), "universe_assets", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_universe_assets_asset_kind"),
        "universe_assets",
        "kind IN ('reference_art','map_illustration','document','voice_recording','sound_effect','music','other')",
    )


def downgrade() -> None:
    op.execute(
        "UPDATE universe_assets SET kind = 'other' WHERE kind IN ('voice_recording','sound_effect','music')"
    )
    op.drop_constraint(
        op.f("ck_universe_assets_asset_kind"), "universe_assets", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_universe_assets_asset_kind"),
        "universe_assets",
        "kind IN ('reference_art','map_illustration','document','other')",
    )
    op.drop_constraint(
        op.f("fk_dialogue_lines_recording_id_voice_recordings"),
        "dialogue_lines",
        type_="foreignkey",
    )
    op.drop_index(op.f("ix_voice_recordings_line_id"), table_name="voice_recordings")
    op.drop_index("ix_voice_queue", table_name="voice_recordings")
    op.drop_table("voice_recordings")
    op.drop_index(op.f("ix_dialogue_lines_project_id"), table_name="dialogue_lines")
    op.drop_table("dialogue_lines")
    op.drop_index(op.f("ix_audio_timelines_project_id"), table_name="audio_timelines")
    op.drop_table("audio_timelines")
    op.drop_index(
        op.f("ix_audio_asset_links_project_id"), table_name="audio_asset_links"
    )
    op.drop_index(op.f("ix_audio_asset_links_asset_id"), table_name="audio_asset_links")
    op.drop_table("audio_asset_links")
    op.drop_index("ix_audio_shelf", table_name="audio_projects")
    op.drop_table("audio_projects")
    op.drop_table("character_voice_profiles")
