from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal
from app.auth.principal import Principal
from app.authz.catalog import PermissionKey
from app.authz.service import resolve_workspace_access
from app.db.session import get_db_session
from app.schemas.activity import ActivityResponse
from app.schemas.common import API_ERROR_RESPONSES, ErrorResponse
from app.services.activity_service import list_activity

router = APIRouter(tags=["activity"], responses=API_ERROR_RESPONSES)


@router.get(
    "/workspaces/{workspace_id}/activity",
    response_model=ActivityResponse,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
async def read_activity(
    workspace_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ActivityResponse:
    await resolve_workspace_access(
        session, principal, workspace_id, PermissionKey.AUDIT_READ
    )
    return ActivityResponse(
        items=await list_activity(session, workspace_id=workspace_id, limit=limit)
    )
