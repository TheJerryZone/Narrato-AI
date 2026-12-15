from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal, require_session
from app.auth.principal import Principal
from app.db.session import get_db_session
from app.schemas.common import API_ERROR_RESPONSES
from app.schemas.organization import (
    ActiveOrganizationRequest,
    ActiveOrganizationResponse,
    MeResponse,
)
from app.services.identity_service import activate_organization, get_me

router = APIRouter(tags=["identity"], responses=API_ERROR_RESPONSES)


@router.get("/me", response_model=MeResponse)
async def read_me(
    request: Request,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> MeResponse:
    return await get_me(session, principal, request.app.state.settings.auth_mode)


@router.put("/me/active-organization", response_model=ActiveOrganizationResponse)
async def set_active_organization(
    payload: ActiveOrganizationRequest,
    principal: Principal = Depends(require_session),
    session: AsyncSession = Depends(get_db_session),
) -> ActiveOrganizationResponse:
    await activate_organization(session, principal, payload.organization_id)
    await session.commit()
    return ActiveOrganizationResponse(active_organization_id=payload.organization_id)
