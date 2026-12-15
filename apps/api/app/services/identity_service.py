from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.principal import Principal
from app.authz.catalog import PermissionKey
from app.core.errors import AuthenticationRequiredError, NotFoundError
from app.models.identity import UserSession
from app.models.organization import Organization, OrganizationMembership
from app.models.rbac import Role, RolePermission
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMembership
from app.schemas.auth import AuthUser
from app.schemas.organization import (
    MeResponse,
    OrganizationSummary,
    WorkspaceSummary,
)


async def list_organization_summaries(
    session: AsyncSession, principal: Principal
) -> tuple[list[OrganizationSummary], list[Organization]]:
    result = await session.execute(
        select(Organization, OrganizationMembership.role, Role.name)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .join(Role, Role.key == OrganizationMembership.role)
        .where(OrganizationMembership.user_id == principal.user_id)
        .order_by(Organization.name, Organization.id)
    )
    summaries: list[OrganizationSummary] = []
    organizations: list[Organization] = []
    for organization, role_key, role_name in result:
        permission_keys = list(
            await session.scalars(
                select(RolePermission.permission_key)
                .where(RolePermission.role_key == role_key)
                .order_by(RolePermission.permission_key)
            )
        )
        if PermissionKey.WORKSPACES_MANAGE.value in permission_keys:
            workspace_query = select(Workspace).where(
                Workspace.organization_id == organization.id
            )
        else:
            workspace_query = (
                select(Workspace)
                .join(
                    WorkspaceMembership,
                    WorkspaceMembership.workspace_id == Workspace.id,
                )
                .where(
                    Workspace.organization_id == organization.id,
                    WorkspaceMembership.user_id == principal.user_id,
                )
            )
        workspaces = await session.scalars(
            workspace_query.order_by(Workspace.name, Workspace.id)
        )
        summaries.append(
            OrganizationSummary(
                id=organization.id,
                name=organization.name,
                slug=organization.slug,
                organization_type=organization.organization_type,
                role=role_key,
                role_name=role_name,
                permissions=permission_keys,
                has_logo=organization.logo_key is not None,
                workspaces=[
                    WorkspaceSummary(
                        id=workspace.id,
                        name=workspace.name,
                        slug=workspace.slug,
                        is_default=workspace.is_default,
                    )
                    for workspace in workspaces
                ],
            )
        )
        organizations.append(organization)
    return summaries, organizations


async def get_me(
    session: AsyncSession,
    principal: Principal,
    auth_mode: str,
) -> MeResponse:
    user = await session.get(User, principal.user_id)
    if user is None or not user.is_active:
        raise AuthenticationRequiredError()
    organizations, organization_models = await list_organization_summaries(
        session, principal
    )
    organization_ids = {organization.id for organization in organization_models}
    active_organization_id = principal.active_organization_id
    if active_organization_id not in organization_ids:
        active_organization_id = (
            organization_models[0].id if organization_models else None
        )
    return MeResponse(
        user=AuthUser(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            email_verified=user.email_verified_at is not None,
        ),
        organizations=organizations,
        active_organization_id=active_organization_id,
        auth_mode=auth_mode,
    )


async def activate_organization(
    session: AsyncSession,
    principal: Principal,
    organization_id: UUID,
) -> None:
    membership_id = await session.scalar(
        select(OrganizationMembership.id).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == principal.user_id,
        )
    )
    if membership_id is None:
        raise NotFoundError("organization_not_found", "Organization not found")
    user_session = await session.get(UserSession, principal.session_id)
    if user_session is None or user_session.revoked_at is not None:
        raise AuthenticationRequiredError()
    user_session.active_organization_id = organization_id
