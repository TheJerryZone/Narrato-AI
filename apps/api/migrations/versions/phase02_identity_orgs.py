"""Phase 02 identity, organizations, authorization, and invitations.

Revision ID: phase02_identity_orgs
Revises: d1c57c16ef73
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "phase02_identity_orgs"
down_revision: str | None = "d1c57c16ef73"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLE_ROWS = (
    ("owner", "Owner", "Full organization control.", 100, True),
    (
        "administrator",
        "Administrator",
        "Manage organization and members, excluding billing.",
        80,
        True,
    ),
    (
        "creative_director",
        "Creative director",
        "Lead creative work and manage universes.",
        60,
        True,
    ),
    ("editor", "Editor", "Create and review creative content.", 50, True),
    ("writer", "Writer", "Create and edit story content.", 40, True),
    (
        "illustrator",
        "Illustrator",
        "Read universe context and upload assets.",
        40,
        True,
    ),
    ("reviewer", "Reviewer", "Review creative content.", 30, True),
    ("viewer", "Viewer", "Read organization and universe data.", 10, True),
)

PERMISSION_ROWS = (
    ("organization.read", "Read organization details."),
    ("organization.update", "Update organization details and logo."),
    ("organization.billing", "Manage organization billing."),
    ("members.read", "Read organization members and invitations."),
    ("members.invite", "Invite members to the organization."),
    ("members.update_role", "Change organization member roles."),
    ("members.remove", "Remove or leave organization membership."),
    ("workspaces.read", "Read workspace details."),
    ("workspaces.manage", "Manage all workspaces in the organization."),
    ("universes.read", "Read story universes."),
    ("universes.create", "Create story universes."),
    ("universes.manage", "Manage all story universes."),
    ("content.create", "Create creative content."),
    ("content.edit", "Edit creative content."),
    ("content.review", "Review creative content."),
    ("content.approve", "Approve creative content."),
    ("assets.read", "Read creative assets."),
    ("assets.upload", "Upload creative assets."),
    ("audit.read", "Read organization activity."),
)

ROLE_PERMISSION_ROWS = (
    ("owner", "organization.read"),
    ("owner", "organization.update"),
    ("owner", "organization.billing"),
    ("owner", "members.read"),
    ("owner", "members.invite"),
    ("owner", "members.update_role"),
    ("owner", "members.remove"),
    ("owner", "workspaces.read"),
    ("owner", "workspaces.manage"),
    ("owner", "universes.read"),
    ("owner", "universes.create"),
    ("owner", "universes.manage"),
    ("owner", "content.create"),
    ("owner", "content.edit"),
    ("owner", "content.review"),
    ("owner", "content.approve"),
    ("owner", "assets.read"),
    ("owner", "assets.upload"),
    ("owner", "audit.read"),
    ("administrator", "organization.read"),
    ("administrator", "organization.update"),
    ("administrator", "members.read"),
    ("administrator", "members.invite"),
    ("administrator", "members.update_role"),
    ("administrator", "members.remove"),
    ("administrator", "workspaces.read"),
    ("administrator", "workspaces.manage"),
    ("administrator", "universes.read"),
    ("administrator", "universes.create"),
    ("administrator", "universes.manage"),
    ("administrator", "content.create"),
    ("administrator", "content.edit"),
    ("administrator", "content.review"),
    ("administrator", "content.approve"),
    ("administrator", "assets.read"),
    ("administrator", "assets.upload"),
    ("administrator", "audit.read"),
    ("creative_director", "organization.read"),
    ("creative_director", "members.read"),
    ("creative_director", "workspaces.read"),
    ("creative_director", "universes.read"),
    ("creative_director", "universes.create"),
    ("creative_director", "universes.manage"),
    ("creative_director", "content.create"),
    ("creative_director", "content.edit"),
    ("creative_director", "content.review"),
    ("creative_director", "content.approve"),
    ("creative_director", "assets.read"),
    ("creative_director", "assets.upload"),
    ("creative_director", "audit.read"),
    ("editor", "organization.read"),
    ("editor", "members.read"),
    ("editor", "workspaces.read"),
    ("editor", "universes.read"),
    ("editor", "universes.create"),
    ("editor", "content.create"),
    ("editor", "content.edit"),
    ("editor", "content.review"),
    ("editor", "content.approve"),
    ("editor", "assets.read"),
    ("editor", "audit.read"),
    ("writer", "organization.read"),
    ("writer", "members.read"),
    ("writer", "workspaces.read"),
    ("writer", "universes.read"),
    ("writer", "universes.create"),
    ("writer", "content.create"),
    ("writer", "content.edit"),
    ("writer", "assets.read"),
    ("illustrator", "organization.read"),
    ("illustrator", "members.read"),
    ("illustrator", "workspaces.read"),
    ("illustrator", "universes.read"),
    ("illustrator", "assets.read"),
    ("illustrator", "assets.upload"),
    ("reviewer", "organization.read"),
    ("reviewer", "members.read"),
    ("reviewer", "workspaces.read"),
    ("reviewer", "universes.read"),
    ("reviewer", "content.review"),
    ("reviewer", "assets.read"),
    ("viewer", "organization.read"),
    ("viewer", "workspaces.read"),
    ("viewer", "universes.read"),
    ("viewer", "assets.read"),
)


def upgrade() -> None:
    op.add_column("users", sa.Column("password_hash", sa.String(255), nullable=True))
    op.add_column(
        "users",
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True)
    )

    op.add_column("organizations", sa.Column("description", sa.Text(), nullable=True))
    op.add_column("organizations", sa.Column("industry", sa.String(120), nullable=True))
    op.add_column(
        "organizations",
        sa.Column(
            "organization_type",
            sa.Enum(
                "manga_publisher",
                "comic_publisher",
                "animation_studio",
                "game_studio",
                "entertainment_company",
                "independent_studio",
                "creative_agency",
                "other",
                name="organization_type",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="other",
            nullable=False,
        ),
    )
    op.add_column(
        "organizations",
        sa.Column(
            "size",
            sa.Enum(
                "1_10",
                "11_50",
                "51_200",
                "201_1000",
                "1001_plus",
                name="organization_size",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=True,
        ),
    )
    op.add_column("organizations", sa.Column("website", sa.String(2048), nullable=True))
    op.add_column("organizations", sa.Column("country", sa.String(2), nullable=True))
    op.add_column(
        "organizations",
        sa.Column(
            "preferred_language", sa.String(35), server_default="en", nullable=False
        ),
    )
    op.add_column(
        "organizations",
        sa.Column("timezone", sa.String(64), server_default="UTC", nullable=False),
    )
    op.add_column("organizations", sa.Column("logo_key", sa.String(512), nullable=True))
    op.add_column(
        "organizations", sa.Column("logo_content_type", sa.String(40), nullable=True)
    )
    op.create_check_constraint(
        op.f("ck_organizations_country_format"),
        "organizations",
        "country IS NULL OR country ~ '^[A-Z]{2}$'",
    )

    op.create_table(
        "roles",
        sa.Column("key", sa.String(40), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("description", sa.String(240), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("is_system", sa.Boolean(), server_default=sa.true(), nullable=False),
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
        sa.PrimaryKeyConstraint("key", name=op.f("pk_roles")),
    )
    op.create_table(
        "permissions",
        sa.Column("key", sa.String(80), nullable=False),
        sa.Column("description", sa.String(240), nullable=False),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_permissions")),
    )
    op.create_table(
        "role_permissions",
        sa.Column("role_key", sa.String(40), nullable=False),
        sa.Column("permission_key", sa.String(80), nullable=False),
        sa.ForeignKeyConstraint(
            ["permission_key"],
            ["permissions.key"],
            name=op.f("fk_role_permissions_permission_key_permissions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["role_key"],
            ["roles.key"],
            name=op.f("fk_role_permissions_role_key_roles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "role_key", "permission_key", name=op.f("pk_role_permissions")
        ),
    )

    op.bulk_insert(
        sa.table(
            "roles",
            sa.column("key", sa.String()),
            sa.column("name", sa.String()),
            sa.column("description", sa.String()),
            sa.column("rank", sa.Integer()),
            sa.column("is_system", sa.Boolean()),
        ),
        [
            {
                "key": key,
                "name": name,
                "description": description,
                "rank": rank,
                "is_system": is_system,
            }
            for key, name, description, rank, is_system in ROLE_ROWS
        ],
    )
    op.bulk_insert(
        sa.table(
            "permissions",
            sa.column("key", sa.String()),
            sa.column("description", sa.String()),
        ),
        [
            {"key": key, "description": description}
            for key, description in PERMISSION_ROWS
        ],
    )
    op.bulk_insert(
        sa.table(
            "role_permissions",
            sa.column("role_key", sa.String()),
            sa.column("permission_key", sa.String()),
        ),
        [
            {"role_key": role_key, "permission_key": permission_key}
            for role_key, permission_key in ROLE_PERMISSION_ROWS
        ],
    )

    op.drop_constraint(
        op.f("ck_organization_memberships_organization_role"),
        "organization_memberships",
        type_="check",
    )
    op.execute(
        """
        UPDATE organization_memberships
        SET role = CASE role
            WHEN 'owner' THEN 'owner'
            WHEN 'admin' THEN 'administrator'
            WHEN 'member' THEN 'editor'
            WHEN 'viewer' THEN 'viewer'
        END
        """
    )
    op.alter_column(
        "organization_memberships",
        "role",
        existing_type=sa.String(),
        type_=sa.String(40),
        existing_nullable=False,
    )
    op.create_foreign_key(
        op.f("fk_organization_memberships_role_roles"),
        "organization_memberships",
        "roles",
        ["role"],
        ["key"],
    )

    op.add_column(
        "workspaces",
        sa.Column("is_default", sa.Boolean(), server_default=sa.false(), nullable=True),
    )
    op.execute(
        """
        WITH ordered_workspaces AS (
            SELECT id,
                row_number() OVER (
                    PARTITION BY organization_id ORDER BY created_at, id
                ) AS position
            FROM workspaces
        )
        UPDATE workspaces
        SET is_default = ordered_workspaces.position = 1
        FROM ordered_workspaces
        WHERE workspaces.id = ordered_workspaces.id
        """
    )
    op.alter_column(
        "workspaces",
        "is_default",
        existing_type=sa.Boolean(),
        nullable=False,
        server_default=sa.false(),
    )
    op.create_index(
        "uq_workspaces_default_organization",
        "workspaces",
        ["organization_id"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )

    op.create_table(
        "workspace_memberships",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["organization_id", "user_id"],
            [
                "organization_memberships.organization_id",
                "organization_memberships.user_id",
            ],
            name=op.f(
                "fk_workspace_memberships_organization_id_organization_memberships"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_workspace_memberships_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "organization_id"],
            ["workspaces.id", "workspaces.organization_id"],
            name=op.f("fk_workspace_memberships_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workspace_memberships")),
        sa.UniqueConstraint(
            "workspace_id",
            "user_id",
            name=op.f("uq_workspace_memberships_workspace_id"),
        ),
    )
    op.create_index(
        op.f("ix_workspace_memberships_user_id"),
        "workspace_memberships",
        ["user_id"],
        unique=False,
    )
    op.execute(
        """
        INSERT INTO workspace_memberships (workspace_id, organization_id, user_id)
        SELECT workspaces.id, workspaces.organization_id, organization_memberships.user_id
        FROM workspaces
        JOIN organization_memberships
          ON organization_memberships.organization_id = workspaces.organization_id
        """
    )

    op.create_table(
        "user_sessions",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("remember", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.String(512), nullable=True),
        sa.Column("active_organization_id", sa.Uuid(), nullable=True),
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["active_organization_id"],
            ["organizations.id"],
            name=op.f("fk_user_sessions_active_organization_id_organizations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_user_sessions_token_hash")),
    )
    op.create_index(
        op.f("ix_user_sessions_user_id"), "user_sessions", ["user_id"], unique=False
    )

    for table_name in ("email_verification_tokens", "password_reset_tokens"):
        op.create_table(
            table_name,
            sa.Column("user_id", sa.Uuid(), nullable=False),
            sa.Column("token_hash", sa.String(64), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "id",
                sa.Uuid(),
                server_default=sa.text("gen_random_uuid()"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(
                ["user_id"],
                ["users.id"],
                name=op.f(f"fk_{table_name}_user_id_users"),
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table_name}")),
            sa.UniqueConstraint("token_hash", name=op.f(f"uq_{table_name}_token_hash")),
        )
        op.create_index(
            op.f(f"ix_{table_name}_user_id"), table_name, ["user_id"], unique=False
        )

    op.create_table(
        "invitations",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("role_key", sa.String(40), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "accepted",
                "declined",
                "revoked",
                name="invitation_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("invited_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("responded_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "last_sent_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("send_count", sa.Integer(), server_default="1", nullable=False),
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
            ["invited_by_user_id"],
            ["users.id"],
            name=op.f("fk_invitations_invited_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_invitations_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["responded_by_user_id"],
            ["users.id"],
            name=op.f("fk_invitations_responded_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["role_key"],
            ["roles.key"],
            name=op.f("fk_invitations_role_key_roles"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invitations")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_invitations_token_hash")),
    )
    op.create_index(
        "uq_invitations_pending_organization_email",
        "invitations",
        ["organization_id", "email"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.create_index(
        "ix_invitations_organization_status",
        "invitations",
        ["organization_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_invitations_organization_status", table_name="invitations")
    op.drop_index("uq_invitations_pending_organization_email", table_name="invitations")
    op.drop_table("invitations")
    for table_name in ("password_reset_tokens", "email_verification_tokens"):
        op.drop_index(op.f(f"ix_{table_name}_user_id"), table_name=table_name)
        op.drop_table(table_name)
    op.drop_index(op.f("ix_user_sessions_user_id"), table_name="user_sessions")
    op.drop_table("user_sessions")
    op.drop_index(
        op.f("ix_workspace_memberships_user_id"),
        table_name="workspace_memberships",
    )
    op.drop_table("workspace_memberships")
    op.drop_index("uq_workspaces_default_organization", table_name="workspaces")
    op.drop_column("workspaces", "is_default")

    op.drop_constraint(
        op.f("fk_organization_memberships_role_roles"),
        "organization_memberships",
        type_="foreignkey",
    )
    op.execute(
        """
        UPDATE organization_memberships
        SET role = CASE role
            WHEN 'owner' THEN 'owner'
            WHEN 'administrator' THEN 'admin'
            WHEN 'viewer' THEN 'viewer'
            ELSE 'member'
        END
        """
    )
    op.alter_column(
        "organization_memberships",
        "role",
        existing_type=sa.String(40),
        type_=sa.String(),
        existing_nullable=False,
    )
    op.create_check_constraint(
        op.f("ck_organization_memberships_organization_role"),
        "organization_memberships",
        "role IN ('owner', 'admin', 'member', 'viewer')",
    )

    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_table("roles")

    op.drop_constraint(
        op.f("ck_organizations_country_format"), "organizations", type_="check"
    )
    for column_name in (
        "logo_content_type",
        "logo_key",
        "timezone",
        "preferred_language",
        "country",
        "website",
        "size",
        "organization_type",
        "industry",
        "description",
    ):
        op.drop_column("organizations", column_name)

    op.drop_column("users", "last_login_at")
    op.drop_column("users", "email_verified_at")
    op.drop_column("users", "password_hash")
