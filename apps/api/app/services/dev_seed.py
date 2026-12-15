from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization, OrganizationMembership
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMembership


async def seed_development_data(
    session: AsyncSession, dev_user_email: str
) -> dict[str, str]:
    email = dev_user_email.strip().lower()
    user = await session.scalar(select(User).where(func.lower(User.email) == email))
    if user is None:
        user = User(
            email=email,
            display_name="Development User",
            is_active=True,
        )
        session.add(user)
        await session.flush()

    organization = await session.scalar(
        select(Organization).where(Organization.slug == "narrato-dev")
    )
    if organization is None:
        organization = Organization(
            name="Narrato Development Studio", slug="narrato-dev"
        )
        session.add(organization)
        await session.flush()

    membership = await session.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization.id,
            OrganizationMembership.user_id == user.id,
        )
    )
    if membership is None:
        session.add(
            OrganizationMembership(
                organization_id=organization.id,
                user_id=user.id,
                role="owner",
            )
        )
    elif membership.role != "owner":
        membership.role = "owner"

    workspace = await session.scalar(
        select(Workspace).where(
            Workspace.organization_id == organization.id,
            Workspace.is_default.is_(True),
        )
    )
    if workspace is None:
        workspace = await session.scalar(
            select(Workspace).where(
                Workspace.organization_id == organization.id,
                Workspace.slug == "main",
            )
        )
    if workspace is None:
        workspace = Workspace(
            organization_id=organization.id,
            name="Main Workspace",
            slug="main",
            is_default=True,
        )
        session.add(workspace)
        await session.flush()
    elif not workspace.is_default:
        workspace.is_default = True

    workspace_membership = await session.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.user_id == user.id,
        )
    )
    if workspace_membership is None:
        session.add(
            WorkspaceMembership(
                workspace_id=workspace.id,
                organization_id=organization.id,
                user_id=user.id,
            )
        )

    await session.commit()
    return {
        "user_id": str(user.id),
        "organization_id": str(organization.id),
        "workspace_id": str(workspace.id),
    }
