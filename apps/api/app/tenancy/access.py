from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.principal import Principal
from app.core.errors import NotFoundError, PermissionDeniedError
from app.models.enums import OrganizationRole
from app.models.organization import OrganizationMembership
from app.models.workspace import Workspace


@dataclass(frozen=True, slots=True)
class WorkspaceAccess:
    workspace: Workspace
    organization_id: UUID
    role: OrganizationRole


async def resolve_workspace_access(
    session: AsyncSession,
    principal: Principal,
    workspace_id: UUID,
    required_roles: set[OrganizationRole],
) -> WorkspaceAccess:
    result = await session.execute(
        select(Workspace, OrganizationMembership.role)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Workspace.organization_id,
        )
        .where(
            Workspace.id == workspace_id,
            OrganizationMembership.user_id == principal.user_id,
        )
    )
    row = result.one_or_none()
    if row is None:
        raise NotFoundError("workspace_not_found", "Workspace not found")
    workspace, role = row
    if role not in required_roles:
        raise PermissionDeniedError()
    return WorkspaceAccess(workspace, workspace.organization_id, role)
