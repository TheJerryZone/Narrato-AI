from enum import StrEnum


class RoleKey(StrEnum):
    OWNER = "owner"
    ADMINISTRATOR = "administrator"
    CREATIVE_DIRECTOR = "creative_director"
    EDITOR = "editor"
    WRITER = "writer"
    ILLUSTRATOR = "illustrator"
    REVIEWER = "reviewer"
    VIEWER = "viewer"


class PermissionKey(StrEnum):
    ORGANIZATION_READ = "organization.read"
    ORGANIZATION_UPDATE = "organization.update"
    ORGANIZATION_BILLING = "organization.billing"
    MEMBERS_READ = "members.read"
    MEMBERS_INVITE = "members.invite"
    MEMBERS_UPDATE_ROLE = "members.update_role"
    MEMBERS_REMOVE = "members.remove"
    WORKSPACES_READ = "workspaces.read"
    WORKSPACES_MANAGE = "workspaces.manage"
    UNIVERSES_READ = "universes.read"
    UNIVERSES_CREATE = "universes.create"
    UNIVERSES_MANAGE = "universes.manage"
    CONTENT_CREATE = "content.create"
    CONTENT_EDIT = "content.edit"
    CONTENT_REVIEW = "content.review"
    CONTENT_APPROVE = "content.approve"
    ASSETS_READ = "assets.read"
    ASSETS_UPLOAD = "assets.upload"
    AUDIT_READ = "audit.read"


ROLE_CATALOG = {
    RoleKey.OWNER: {
        "name": "Owner",
        "description": "Full organization control.",
        "rank": 100,
    },
    RoleKey.ADMINISTRATOR: {
        "name": "Administrator",
        "description": "Manage organization and members, excluding billing.",
        "rank": 80,
    },
    RoleKey.CREATIVE_DIRECTOR: {
        "name": "Creative director",
        "description": "Lead creative work and manage universes.",
        "rank": 60,
    },
    RoleKey.EDITOR: {
        "name": "Editor",
        "description": "Create and review creative content.",
        "rank": 50,
    },
    RoleKey.WRITER: {
        "name": "Writer",
        "description": "Create and edit story content.",
        "rank": 40,
    },
    RoleKey.ILLUSTRATOR: {
        "name": "Illustrator",
        "description": "Read universe context and upload assets.",
        "rank": 40,
    },
    RoleKey.REVIEWER: {
        "name": "Reviewer",
        "description": "Review creative content.",
        "rank": 30,
    },
    RoleKey.VIEWER: {
        "name": "Viewer",
        "description": "Read organization and universe data.",
        "rank": 10,
    },
}

PERMISSION_DESCRIPTIONS = {
    PermissionKey.ORGANIZATION_READ: "Read organization details.",
    PermissionKey.ORGANIZATION_UPDATE: "Update organization details and logo.",
    PermissionKey.ORGANIZATION_BILLING: "Manage organization billing.",
    PermissionKey.MEMBERS_READ: "Read organization members and invitations.",
    PermissionKey.MEMBERS_INVITE: "Invite members to the organization.",
    PermissionKey.MEMBERS_UPDATE_ROLE: "Change organization member roles.",
    PermissionKey.MEMBERS_REMOVE: "Remove or leave organization membership.",
    PermissionKey.WORKSPACES_READ: "Read workspace details.",
    PermissionKey.WORKSPACES_MANAGE: "Manage all workspaces in the organization.",
    PermissionKey.UNIVERSES_READ: "Read story universes.",
    PermissionKey.UNIVERSES_CREATE: "Create story universes.",
    PermissionKey.UNIVERSES_MANAGE: "Manage all story universes.",
    PermissionKey.CONTENT_CREATE: "Create creative content.",
    PermissionKey.CONTENT_EDIT: "Edit creative content.",
    PermissionKey.CONTENT_REVIEW: "Review creative content.",
    PermissionKey.CONTENT_APPROVE: "Approve creative content.",
    PermissionKey.ASSETS_READ: "Read creative assets.",
    PermissionKey.ASSETS_UPLOAD: "Upload creative assets.",
    PermissionKey.AUDIT_READ: "Read organization activity.",
}

ROLE_PERMISSIONS = {
    RoleKey.OWNER: frozenset(PermissionKey),
    RoleKey.ADMINISTRATOR: frozenset(PermissionKey)
    - {PermissionKey.ORGANIZATION_BILLING},
    RoleKey.CREATIVE_DIRECTOR: frozenset(
        {
            PermissionKey.ORGANIZATION_READ,
            PermissionKey.MEMBERS_READ,
            PermissionKey.WORKSPACES_READ,
            PermissionKey.UNIVERSES_READ,
            PermissionKey.UNIVERSES_CREATE,
            PermissionKey.UNIVERSES_MANAGE,
            PermissionKey.CONTENT_CREATE,
            PermissionKey.CONTENT_EDIT,
            PermissionKey.CONTENT_REVIEW,
            PermissionKey.CONTENT_APPROVE,
            PermissionKey.ASSETS_READ,
            PermissionKey.ASSETS_UPLOAD,
            PermissionKey.AUDIT_READ,
        }
    ),
    RoleKey.EDITOR: frozenset(
        {
            PermissionKey.ORGANIZATION_READ,
            PermissionKey.MEMBERS_READ,
            PermissionKey.WORKSPACES_READ,
            PermissionKey.UNIVERSES_READ,
            PermissionKey.UNIVERSES_CREATE,
            PermissionKey.CONTENT_CREATE,
            PermissionKey.CONTENT_EDIT,
            PermissionKey.CONTENT_REVIEW,
            PermissionKey.CONTENT_APPROVE,
            PermissionKey.ASSETS_READ,
            PermissionKey.AUDIT_READ,
        }
    ),
    RoleKey.WRITER: frozenset(
        {
            PermissionKey.ORGANIZATION_READ,
            PermissionKey.MEMBERS_READ,
            PermissionKey.WORKSPACES_READ,
            PermissionKey.UNIVERSES_READ,
            PermissionKey.UNIVERSES_CREATE,
            PermissionKey.CONTENT_CREATE,
            PermissionKey.CONTENT_EDIT,
            PermissionKey.ASSETS_READ,
        }
    ),
    RoleKey.ILLUSTRATOR: frozenset(
        {
            PermissionKey.ORGANIZATION_READ,
            PermissionKey.MEMBERS_READ,
            PermissionKey.WORKSPACES_READ,
            PermissionKey.UNIVERSES_READ,
            PermissionKey.ASSETS_READ,
            PermissionKey.ASSETS_UPLOAD,
        }
    ),
    RoleKey.REVIEWER: frozenset(
        {
            PermissionKey.ORGANIZATION_READ,
            PermissionKey.MEMBERS_READ,
            PermissionKey.WORKSPACES_READ,
            PermissionKey.UNIVERSES_READ,
            PermissionKey.CONTENT_REVIEW,
            PermissionKey.ASSETS_READ,
        }
    ),
    RoleKey.VIEWER: frozenset(
        {
            PermissionKey.ORGANIZATION_READ,
            PermissionKey.WORKSPACES_READ,
            PermissionKey.UNIVERSES_READ,
            PermissionKey.ASSETS_READ,
        }
    ),
}
