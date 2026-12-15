import hashlib
from datetime import UTC, datetime, timedelta
from typing import Protocol

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.principal import Principal
from app.core.config import Settings
from app.core.errors import AuthenticationRequiredError
from app.models.identity import UserSession
from app.models.user import User


class AuthBackend(Protocol):
    async def authenticate(
        self, request: Request, session: AsyncSession
    ) -> Principal: ...


class DevelopmentAuthBackend:
    def __init__(self, default_email: str) -> None:
        self.default_email = default_email.lower()

    async def authenticate(self, request: Request, session: AsyncSession) -> Principal:
        email = (
            request.headers.get("X-Narrato-Dev-User", self.default_email)
            .strip()
            .lower()
        )
        user = await session.scalar(
            select(User).where(
                func.lower(User.email) == email, User.is_active.is_(True)
            )
        )
        if user is None:
            raise AuthenticationRequiredError()
        return Principal(
            user_id=user.id,
            email=user.email,
            email_verified=user.email_verified_at is not None,
        )


class SessionAuthBackend:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def authenticate(self, request: Request, session: AsyncSession) -> Principal:
        authorization = request.headers.get("Authorization", "")
        scheme, separator, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not separator or not token.strip():
            raise AuthenticationRequiredError()

        token_hash = hashlib.sha256(token.strip().encode()).hexdigest()
        result = await session.execute(
            select(UserSession, User)
            .join(User, User.id == UserSession.user_id)
            .where(UserSession.token_hash == token_hash)
        )
        row = result.one_or_none()
        if row is None:
            raise AuthenticationRequiredError()

        user_session, user = row
        now = datetime.now(UTC)
        if (
            user_session.revoked_at is not None
            or user_session.expires_at <= now
            or user_session.absolute_expires_at <= now
            or not user.is_active
        ):
            raise AuthenticationRequiredError()

        if now - user_session.last_seen_at >= timedelta(minutes=5):
            idle_duration = (
                timedelta(days=self.settings.session_remember_days)
                if user_session.remember
                else timedelta(hours=self.settings.session_idle_hours)
            )
            user_session.last_seen_at = now
            user_session.expires_at = min(
                now + idle_duration, user_session.absolute_expires_at
            )
            await session.commit()

        return Principal(
            user_id=user.id,
            email=user.email,
            session_id=user_session.id,
            active_organization_id=user_session.active_organization_id,
            email_verified=user.email_verified_at is not None,
        )
