from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import OrganizationRole
from app.models.organization import Organization, OrganizationMembership
from app.models.user import User
from app.models.workspace import Workspace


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
                role=OrganizationRole.OWNER,
            )
        )
    elif membership.role != OrganizationRole.OWNER:
        membership.role = OrganizationRole.OWNER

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
        )
        session.add(workspace)

    await session.commit()
    return {
        "user_id": str(user.id),
        "organization_id": str(organization.id),
        "workspace_id": str(workspace.id),
    }
