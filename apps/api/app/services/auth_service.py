from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.rate_limit import get_client_ip, get_client_user_agent
from app.auth.tokens import hash_token, new_token
from app.core.config import Settings
from app.models.identity import UserSession
from app.models.organization import Organization, OrganizationMembership
from app.models.user import User


def token_pair() -> tuple[str, str]:
    token = new_token()
    return token, hash_token(token)


async def create_session(
    session: AsyncSession,
    user: User,
    request: Request,
    settings: Settings,
    *,
    remember: bool,
    active_organization_id: UUID | None,
) -> tuple[UserSession, str]:
    now = datetime.now(UTC)
    if remember:
        absolute_expires_at = now + timedelta(days=settings.session_remember_days)
        expires_at = absolute_expires_at
    else:
        absolute_expires_at = now + timedelta(hours=settings.session_absolute_hours)
        expires_at = min(
            now + timedelta(hours=settings.session_idle_hours), absolute_expires_at
        )
    token, token_hash = token_pair()
    user_session = UserSession(
        user_id=user.id,
        token_hash=token_hash,
        remember=remember,
        created_at=now,
        last_seen_at=now,
        expires_at=expires_at,
        absolute_expires_at=absolute_expires_at,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
        active_organization_id=active_organization_id,
    )
    session.add(user_session)
    await session.flush()
    return user_session, token


async def first_organization_id(session: AsyncSession, user_id: UUID) -> UUID | None:
    return await session.scalar(
        select(Organization.id)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .where(OrganizationMembership.user_id == user_id)
        .order_by(Organization.name, Organization.id)
        .limit(1)
    )
