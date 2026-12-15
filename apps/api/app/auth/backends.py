from typing import Protocol

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.principal import Principal
from app.core.errors import AuthenticationRequiredError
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
        return Principal(user_id=user.id, email=user.email)
