from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal
from app.auth.principal import Principal
from app.db.session import get_db_session
from app.schemas.common import ErrorResponse
from app.schemas.me import MeResponse
from app.services.identity_service import get_me

router = APIRouter(tags=["identity"])


@router.get("/me", response_model=MeResponse, responses={401: {"model": ErrorResponse}})
async def read_me(
    request: Request,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> MeResponse:
    return await get_me(session, principal, request.app.state.settings.auth_mode)
