from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.principal import Principal
from app.authz.catalog import PermissionKey, RoleKey
from app.core.errors import NotFoundError, PermissionDeniedError
from app.models.organization import Organization, OrganizationMembership
from app.models.rbac import Role, RolePermission
from app.models.universe import Universe
from app.models.workspace import Workspace, WorkspaceMembership


@dataclass(frozen=True, slots=True)
class OrganizationAccess:
    organization: Organization
    role_key: str
    rank: int
    permissions: frozenset[str]


@dataclass(frozen=True, slots=True)
class WorkspaceAccess:
    workspace: Workspace
    organization_id: UUID
    role_key: str
    rank: int
    permissions: frozenset[str]


async def load_organization_access(
    session: AsyncSession,
    principal: Principal,
    organization_id: UUID,
) -> OrganizationAccess:
    result = await session.execute(
        select(Organization, Role.key, Role.rank)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .join(Role, OrganizationMembership.role == Role.key)
        .where(
            Organization.id == organization_id,
            OrganizationMembership.user_id == principal.user_id,
        )
    )
    row = result.one_or_none()
    if row is None:
        raise NotFoundError("organization_not_found", "Organization not found")
    organization, role_key, rank = row
    permissions = await session.scalars(
        select(RolePermission.permission_key).where(RolePermission.role_key == role_key)
    )
    return OrganizationAccess(
        organization=organization,
        role_key=role_key,
        rank=rank,
        permissions=frozenset(permissions),
    )


def require(
    access: OrganizationAccess | WorkspaceAccess, permission: PermissionKey
) -> None:
    if permission.value not in access.permissions:
        raise PermissionDeniedError()


async def resolve_workspace_access(
    session: AsyncSession,
    principal: Principal,
    workspace_id: UUID,
    permission: PermissionKey,
) -> WorkspaceAccess:
    access_result = await session.execute(
        select(Workspace, Organization, Role.key, Role.rank)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Workspace.organization_id,
        )
        .join(Organization, Organization.id == Workspace.organization_id)
        .join(Role, OrganizationMembership.role == Role.key)
        .where(
            Workspace.id == workspace_id,
            OrganizationMembership.user_id == principal.user_id,
        )
    )
    row = access_result.one_or_none()
    if row is None:
        raise NotFoundError("workspace_not_found", "Workspace not found")
    workspace, _, role_key, rank = row
    permissions = await session.scalars(
        select(RolePermission.permission_key).where(RolePermission.role_key == role_key)
    )
    permission_set = frozenset(permissions)
    is_workspace_member = await session.scalar(
        select(WorkspaceMembership.id).where(
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.user_id == principal.user_id,
        )
    )
    if (
        is_workspace_member is None
        and PermissionKey.WORKSPACES_MANAGE.value not in permission_set
    ):
        raise NotFoundError("workspace_not_found", "Workspace not found")
    access = WorkspaceAccess(
        workspace=workspace,
        organization_id=workspace.organization_id,
        role_key=role_key,
        rank=rank,
        permissions=permission_set,
    )
    require(access, permission)
    return access


@dataclass(frozen=True, slots=True)
class UniverseAccess:
    universe: Universe
    workspace_access: WorkspaceAccess


async def resolve_universe_access(
    session: AsyncSession,
    principal: Principal,
    universe_id: UUID,
    permission: PermissionKey,
) -> UniverseAccess:
    universe = await session.scalar(select(Universe).where(Universe.id == universe_id))
    if universe is None:
        raise NotFoundError("universe_not_found", "Universe not found")
    workspace_access = await resolve_workspace_access(
        session, principal, universe.workspace_id, permission
    )
    return UniverseAccess(universe=universe, workspace_access=workspace_access)


def can_manage(
    actor: OrganizationAccess,
    target_rank: int,
    new_rank: int | None,
    permission: PermissionKey,
) -> None:
    is_owner = actor.role_key == RoleKey.OWNER.value
    require(actor, permission)
    if not is_owner:
        if actor.rank <= target_rank or (
            new_rank is not None and actor.rank <= new_rank
        ):
            raise PermissionDeniedError()
