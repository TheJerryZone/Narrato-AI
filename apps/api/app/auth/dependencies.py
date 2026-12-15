from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.backends import DevelopmentAuthBackend
from app.auth.principal import Principal
from app.core.config import Settings
from app.core.errors import AuthenticationRequiredError
from app.db.session import get_db_session


async def get_principal(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> Principal:
    settings: Settings = request.app.state.settings
    if settings.auth_mode == "disabled":
        raise AuthenticationRequiredError()
    backend = DevelopmentAuthBackend(settings.dev_user_email)
    return await backend.authenticate(request, session)
