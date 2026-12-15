from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.backends import DevelopmentAuthBackend, SessionAuthBackend
from app.auth.principal import Principal
from app.core.config import Settings
from app.core.errors import AppError
from app.db.session import get_db_session


async def get_principal(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> Principal:
    settings: Settings = request.app.state.settings
    backend = (
        SessionAuthBackend(settings)
        if settings.auth_mode == "session"
        else DevelopmentAuthBackend(settings.dev_user_email)
    )
    return await backend.authenticate(request, session)


async def require_session(
    principal: Principal = Depends(get_principal),
) -> Principal:
    if principal.session_id is None:
        raise AppError(
            "session_required",
            "A session is required for this operation",
            409,
        )
    return principal
