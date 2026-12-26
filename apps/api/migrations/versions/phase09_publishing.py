"""publishing

Revision ID: phase09_publishing
Revises: phase08_sound
Create Date: 2026-12-26 22:30:09.239813
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "phase09_publishing"
down_revision: str | None = "phase08_sound"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "creator_profiles",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("handle", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("bio", sa.String(), nullable=False),
        sa.Column("links", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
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
            name=op.f("fk_creator_profiles_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("organization_id", name=op.f("pk_creator_profiles")),
        sa.UniqueConstraint("handle", name=op.f("uq_creator_profiles_handle")),
    )
    op.create_table(
        "reader_profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("keep_history", sa.Boolean(), nullable=False),
        sa.Column("show_mature", sa.Boolean(), nullable=False),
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
            ["user_id"],
            ["users.id"],
            name=op.f("fk_reader_profiles_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_reader_profiles")),
    )
    op.create_table(
        "follows",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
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
            ["organization_id"],
            ["creator_profiles.organization_id"],
            name=op.f("fk_follows_organization_id_creator_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_follows_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_follows")),
        sa.UniqueConstraint(
            "user_id", "organization_id", name=op.f("uq_follows_user_id")
        ),
    )
    op.create_index(
        op.f("ix_follows_organization_id"), "follows", ["organization_id"], unique=False
    )
    op.create_table(
        "publication_series",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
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
            name=op.f("fk_publication_series_author_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_publication_series_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_publication_series")),
    )
    op.create_index(
        op.f("ix_publication_series_organization_id"),
        "publication_series",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_publication_series_universe_id"),
        "publication_series",
        ["universe_id"],
        unique=False,
    )
    op.create_table(
        "publications",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("universe_id", sa.Uuid(), nullable=False),
        sa.Column("series_id", sa.Uuid(), nullable=True),
        sa.Column("series_position", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("author", sa.String(), nullable=False),
        sa.Column("genre", sa.String(), nullable=False),
        sa.Column("tags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("language", sa.String(), nullable=False),
        sa.Column("age_rating", sa.String(), nullable=False),
        sa.Column("direction", sa.String(), nullable=False),
        sa.Column("cover_key", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("visibility", sa.String(), nullable=False),
        sa.Column("release_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("access", sa.String(), nullable=False),
        sa.Column("comments_open", sa.Boolean(), nullable=False),
        sa.Column("featured", sa.Boolean(), nullable=False),
        sa.Column("blocked_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "access IN ('free','paid')", name=op.f("ck_publications_access")
        ),
        sa.CheckConstraint(
            "status IN ('draft','published','archived')",
            name=op.f("ck_publications_status"),
        ),
        sa.CheckConstraint(
            "visibility IN ('private','unlisted','public','invite')",
            name=op.f("ck_publications_visibility"),
        ),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["users.id"],
            name=op.f("fk_publications_author_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["series_id"],
            ["publication_series.id"],
            name=op.f("fk_publications_series_id_publication_series"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["universe_id", "organization_id"],
            ["universes.id", "universes.organization_id"],
            name=op.f("fk_publications_universe_id_universes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_publications")),
        sa.UniqueConstraint("slug", name=op.f("uq_publications_slug")),
    )
    op.create_index(
        "ix_publication_discovery",
        "publications",
        ["visibility", "status", "release_at"],
        unique=False,
    )
    op.create_index(
        "ix_publication_shelf",
        "publications",
        ["organization_id", "updated_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_publications_series_id"), "publications", ["series_id"], unique=False
    )
    op.create_index(
        op.f("ix_publications_universe_id"),
        "publications",
        ["universe_id"],
        unique=False,
    )
    op.create_table(
        "content_entitlements",
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("publication_id", sa.Uuid(), nullable=False),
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
            name=op.f("fk_content_entitlements_author_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["publication_id"],
            ["publications.id"],
            name=op.f("fk_content_entitlements_publication_id_publications"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_content_entitlements")),
        sa.UniqueConstraint(
            "publication_id",
            "email",
            name=op.f("uq_content_entitlements_publication_id"),
        ),
    )
    op.create_index(
        op.f("ix_content_entitlements_email"),
        "content_entitlements",
        ["email"],
        unique=False,
    )
    op.create_index(
        op.f("ix_content_entitlements_publication_id"),
        "content_entitlements",
        ["publication_id"],
        unique=False,
    )
    op.create_table(
        "publication_chapters",
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("number", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("part", sa.Integer(), nullable=True),
        sa.Column("part_title", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("release_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("access", sa.String(), nullable=False),
        sa.Column("live_id", sa.Uuid(), nullable=True),
        sa.Column("publication_id", sa.Uuid(), nullable=False),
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
        sa.CheckConstraint(
            "access IN ('free','paid')", name=op.f("ck_publication_chapters_access")
        ),
        sa.CheckConstraint(
            "status IN ('draft','published')",
            name=op.f("ck_publication_chapters_status"),
        ),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["users.id"],
            name=op.f("fk_publication_chapters_author_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["publication_id"],
            ["publications.id"],
            name=op.f("fk_publication_chapters_publication_id_publications"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_publication_chapters")),
    )
    op.create_index(
        op.f("ix_publication_chapters_publication_id"),
        "publication_chapters",
        ["publication_id"],
        unique=False,
    )
    op.create_table(
        "reactions",
        sa.Column("user_id", sa.Uuid(), nullable=False),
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
        sa.Column("publication_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["publication_id"],
            ["publications.id"],
            name=op.f("fk_reactions_publication_id_publications"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_reactions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reactions")),
        sa.UniqueConstraint(
            "user_id", "publication_id", name=op.f("uq_reactions_user_id")
        ),
    )
    op.create_index(
        op.f("ix_reactions_publication_id"),
        "reactions",
        ["publication_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_reactions_user_id"), "reactions", ["user_id"], unique=False
    )
    op.create_table(
        "bookmarks",
        sa.Column("chapter_id", sa.Uuid(), nullable=True),
        sa.Column("position", sa.Double(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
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
        sa.Column("publication_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["chapter_id"],
            ["publication_chapters.id"],
            name=op.f("fk_bookmarks_chapter_id_publication_chapters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["publication_id"],
            ["publications.id"],
            name=op.f("fk_bookmarks_publication_id_publications"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_bookmarks_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bookmarks")),
    )
    op.create_index(
        op.f("ix_bookmarks_publication_id"),
        "bookmarks",
        ["publication_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_bookmarks_user_id"), "bookmarks", ["user_id"], unique=False
    )
    op.create_index(
        "uq_bookmark",
        "bookmarks",
        ["user_id", "publication_id", "chapter_id"],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    op.create_table(
        "publication_comments",
        sa.Column("chapter_id", sa.Uuid(), nullable=True),
        sa.Column("body", sa.String(), nullable=False),
        sa.Column("hidden_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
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
        sa.Column("publication_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["chapter_id"],
            ["publication_chapters.id"],
            name=op.f("fk_publication_comments_chapter_id_publication_chapters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["publication_id"],
            ["publications.id"],
            name=op.f("fk_publication_comments_publication_id_publications"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_publication_comments_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_publication_comments")),
    )
    op.create_index(
        op.f("ix_publication_comments_publication_id"),
        "publication_comments",
        ["publication_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_publication_comments_user_id"),
        "publication_comments",
        ["user_id"],
        unique=False,
    )
    op.create_table(
        "reading_events",
        sa.Column("chapter_id", sa.Uuid(), nullable=False),
        sa.Column("reader", sa.String(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("publication_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["chapter_id"],
            ["publication_chapters.id"],
            name=op.f("fk_reading_events_chapter_id_publication_chapters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["publication_id"],
            ["publications.id"],
            name=op.f("fk_reading_events_publication_id_publications"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reading_events")),
        sa.UniqueConstraint(
            "chapter_id",
            "reader",
            "kind",
            "day",
            name=op.f("uq_reading_events_chapter_id"),
        ),
    )
    op.create_index(
        op.f("ix_reading_events_publication_id"),
        "reading_events",
        ["publication_id"],
        unique=False,
    )
    op.create_index(
        "ix_reading_recent", "reading_events", ["day", "publication_id"], unique=False
    )
    op.create_table(
        "reading_progress",
        sa.Column("chapter_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Double(), nullable=False),
        sa.Column("completed", sa.Boolean(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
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
        sa.Column("publication_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["chapter_id"],
            ["publication_chapters.id"],
            name=op.f("fk_reading_progress_chapter_id_publication_chapters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["publication_id"],
            ["publications.id"],
            name=op.f("fk_reading_progress_publication_id_publications"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_reading_progress_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reading_progress")),
        sa.UniqueConstraint(
            "user_id", "chapter_id", name=op.f("uq_reading_progress_user_id")
        ),
    )
    op.create_index(
        op.f("ix_reading_progress_publication_id"),
        "reading_progress",
        ["publication_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_reading_progress_user_id"),
        "reading_progress",
        ["user_id"],
        unique=False,
    )
    op.create_table(
        "content_reports",
        sa.Column("comment_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("detail", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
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
        sa.Column("publication_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["comment_id"],
            ["publication_comments.id"],
            name=op.f("fk_content_reports_comment_id_publication_comments"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["publication_id"],
            ["publications.id"],
            name=op.f("fk_content_reports_publication_id_publications"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_content_reports_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_content_reports")),
    )
    op.create_index(
        op.f("ix_content_reports_publication_id"),
        "content_reports",
        ["publication_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_content_reports_user_id"), "content_reports", ["user_id"], unique=False
    )
    op.create_index(
        "uq_open_report",
        "content_reports",
        ["user_id", "publication_id", "comment_id"],
        unique=True,
        postgresql_where=sa.text("status = 'open'"),
        postgresql_nulls_not_distinct=True,
    )
    op.create_table(
        "publication_versions",
        sa.Column("chapter_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("note", sa.String(), nullable=False),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("story_id", sa.Uuid(), nullable=True),
        sa.Column("visual_id", sa.Uuid(), nullable=True),
        sa.Column("animation_id", sa.Uuid(), nullable=True),
        sa.Column("audio_id", sa.Uuid(), nullable=True),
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
            name=op.f("fk_publication_versions_animation_id_animation_projects"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["audio_id"],
            ["audio_projects.id"],
            name=op.f("fk_publication_versions_audio_id_audio_projects"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["users.id"],
            name=op.f("fk_publication_versions_author_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["chapter_id"],
            ["publication_chapters.id"],
            name=op.f("fk_publication_versions_chapter_id_publication_chapters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["story_id"],
            ["stories.id"],
            name=op.f("fk_publication_versions_story_id_stories"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["visual_id"],
            ["visual_projects.id"],
            name=op.f("fk_publication_versions_visual_id_visual_projects"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_publication_versions")),
        sa.UniqueConstraint(
            "chapter_id", "version", name=op.f("uq_publication_versions_chapter_id")
        ),
    )
    op.create_foreign_key(
        "fk_publication_chapters_live_id",
        "publication_chapters",
        "publication_versions",
        ["live_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_publication_chapters_live_id", "publication_chapters", type_="foreignkey"
    )
    op.drop_table("publication_versions")
    op.drop_index(
        "uq_open_report",
        table_name="content_reports",
        postgresql_where=sa.text("status = 'open'"),
        postgresql_nulls_not_distinct=True,
    )
    op.drop_index(op.f("ix_content_reports_user_id"), table_name="content_reports")
    op.drop_index(
        op.f("ix_content_reports_publication_id"), table_name="content_reports"
    )
    op.drop_table("content_reports")
    op.drop_index(op.f("ix_reading_progress_user_id"), table_name="reading_progress")
    op.drop_index(
        op.f("ix_reading_progress_publication_id"), table_name="reading_progress"
    )
    op.drop_table("reading_progress")
    op.drop_index("ix_reading_recent", table_name="reading_events")
    op.drop_index(op.f("ix_reading_events_publication_id"), table_name="reading_events")
    op.drop_table("reading_events")
    op.drop_index(
        op.f("ix_publication_comments_user_id"), table_name="publication_comments"
    )
    op.drop_index(
        op.f("ix_publication_comments_publication_id"),
        table_name="publication_comments",
    )
    op.drop_table("publication_comments")
    op.drop_index(
        "uq_bookmark", table_name="bookmarks", postgresql_nulls_not_distinct=True
    )
    op.drop_index(op.f("ix_bookmarks_user_id"), table_name="bookmarks")
    op.drop_index(op.f("ix_bookmarks_publication_id"), table_name="bookmarks")
    op.drop_table("bookmarks")
    op.drop_index(op.f("ix_reactions_user_id"), table_name="reactions")
    op.drop_index(op.f("ix_reactions_publication_id"), table_name="reactions")
    op.drop_table("reactions")
    op.drop_index(
        op.f("ix_publication_chapters_publication_id"),
        table_name="publication_chapters",
    )
    op.drop_table("publication_chapters")
    op.drop_index(
        op.f("ix_content_entitlements_publication_id"),
        table_name="content_entitlements",
    )
    op.drop_index(
        op.f("ix_content_entitlements_email"), table_name="content_entitlements"
    )
    op.drop_table("content_entitlements")
    op.drop_index(op.f("ix_publications_universe_id"), table_name="publications")
    op.drop_index(op.f("ix_publications_series_id"), table_name="publications")
    op.drop_index("ix_publication_shelf", table_name="publications")
    op.drop_index("ix_publication_discovery", table_name="publications")
    op.drop_table("publications")
    op.drop_index(
        op.f("ix_publication_series_universe_id"), table_name="publication_series"
    )
    op.drop_index(
        op.f("ix_publication_series_organization_id"), table_name="publication_series"
    )
    op.drop_table("publication_series")
    op.drop_index(op.f("ix_follows_organization_id"), table_name="follows")
    op.drop_table("follows")
    op.drop_table("reader_profiles")
    op.drop_table("creator_profiles")
