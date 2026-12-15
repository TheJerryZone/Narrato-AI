import re
import unicodedata
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import OrganizationSize, OrganizationType
from app.models.organization import Organization, OrganizationMembership
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMembership
from app.services.audit_service import record_event


def organization_slug_base(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name)
    ascii_name = normalized.encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")
    return slug or "organization"


async def unique_organization_slug(session: AsyncSession, name: str) -> str:
    base = organization_slug_base(name)
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
        {"lock_key": f"organization-slug:{base}"},
    )
    for number in range(1, 1_000_000):
        suffix = "" if number == 1 else f"-{number}"
        candidate = f"{base[: 80 - len(suffix)].rstrip('-')}{suffix}"
        exists = await session.scalar(
            select(Organization.id).where(Organization.slug == candidate).limit(1)
        )
        if exists is None:
            return candidate
    raise RuntimeError("Unable to allocate an organization slug")


async def create_organization(
    session: AsyncSession,
    *,
    owner: User,
    name: str,
    organization_type: OrganizationType,
    description: str | None = None,
    industry: str | None = None,
    size: OrganizationSize | None = None,
    website: str | None = None,
    country: str | None = None,
    preferred_language: str = "en",
    timezone: str = "UTC",
) -> Organization:
    organization = Organization(
        name=name,
        slug=await unique_organization_slug(session, name),
        organization_type=organization_type,
        description=description,
        industry=industry,
        size=size,
        website=website,
        country=country,
        preferred_language=preferred_language,
        timezone=timezone,
    )
    session.add(organization)
    await session.flush()
    workspace = Workspace(
        organization_id=organization.id,
        name="Main Workspace",
        slug="main-workspace",
        is_default=True,
    )
    session.add(workspace)
    await session.flush()
    session.add(
        OrganizationMembership(
            organization_id=organization.id,
            user_id=owner.id,
            role="owner",
        )
    )
    session.add(
        WorkspaceMembership(
            organization_id=organization.id,
            workspace_id=workspace.id,
            user_id=owner.id,
        )
    )
    record_event(
        session,
        organization_id=organization.id,
        workspace_id=workspace.id,
        actor_user_id=owner.id,
        action="organization.created",
        target_type="organization",
        target_id=organization.id,
        metadata={"name": name},
    )
    return organization


async def add_member_to_default_workspace(
    session: AsyncSession,
    *,
    organization_id: UUID,
    user_id: UUID,
    role: str,
) -> None:
    workspace = await session.scalar(
        select(Workspace)
        .where(
            Workspace.organization_id == organization_id,
            Workspace.is_default.is_(True),
        )
        .limit(1)
    )
    if workspace is None:
        raise RuntimeError("Organization does not have a default workspace")
    session.add(
        OrganizationMembership(
            organization_id=organization_id,
            user_id=user_id,
            role=role,
        )
    )
    session.add(
        WorkspaceMembership(
            organization_id=organization_id,
            workspace_id=workspace.id,
            user_id=user_id,
        )
    )
