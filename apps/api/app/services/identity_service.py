from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.principal import Principal
from app.models.organization import Organization, OrganizationMembership
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.me import (
    MeResponse,
    OrganizationSummary,
    UserSummary,
    WorkspaceSummary,
)


async def get_me(
    session: AsyncSession,
    principal: Principal,
    auth_mode: str,
) -> MeResponse:
    user = await session.get(User, principal.user_id)
    if user is None or not user.is_active:
        from app.core.errors import AuthenticationRequiredError

        raise AuthenticationRequiredError()
    memberships = await session.execute(
        select(Organization, OrganizationMembership.role)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .where(OrganizationMembership.user_id == principal.user_id)
        .order_by(Organization.name)
    )
    organizations: list[OrganizationSummary] = []
    for organization, role in memberships:
        workspaces = await session.scalars(
            select(Workspace)
            .where(Workspace.organization_id == organization.id)
            .order_by(Workspace.name)
        )
        organizations.append(
            OrganizationSummary(
                id=organization.id,
                name=organization.name,
                slug=organization.slug,
                role=role.value,
                workspaces=[
                    WorkspaceSummary(
                        id=workspace.id, name=workspace.name, slug=workspace.slug
                    )
                    for workspace in workspaces
                ],
            )
        )
    return MeResponse(
        user=UserSummary(id=user.id, email=user.email, display_name=user.display_name),
        organizations=organizations,
        auth_mode=auth_mode,
    )
