from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal
from app.auth.principal import Principal
from app.db.session import get_db_session
from app.models.enums import OrganizationRole
from app.schemas.common import ErrorResponse, Page
from app.schemas.universe import UniverseCreate, UniverseRead
from app.services.universe_service import (
    create_universe,
    get_universe,
    list_universes,
)
from app.tenancy.access import WorkspaceAccess, resolve_workspace_access

router = APIRouter(tags=["universes"])
ALL_ORGANIZATION_ROLES = set(OrganizationRole)
WRITER_ROLES = {
    OrganizationRole.OWNER,
    OrganizationRole.ADMIN,
    OrganizationRole.MEMBER,
}


@router.get(
    "/workspaces/{workspace_id}/universes",
    response_model=Page[UniverseRead],
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
async def read_universes(
    workspace_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> Page[UniverseRead]:
    await resolve_workspace_access(
        session, principal, workspace_id, ALL_ORGANIZATION_ROLES
    )
    items, total = await list_universes(session, workspace_id, limit, offset)
    return Page[UniverseRead](items=items, total=total, limit=limit, offset=offset)


@router.post(
    "/workspaces/{workspace_id}/universes",
    response_model=UniverseRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
async def create_workspace_universe(
    workspace_id: UUID,
    payload: UniverseCreate,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> UniverseRead:
    access: WorkspaceAccess = await resolve_workspace_access(
        session, principal, workspace_id, WRITER_ROLES
    )
    return await create_universe(session, principal, access, payload)


@router.get(
    "/workspaces/{workspace_id}/universes/{universe_id}",
    response_model=UniverseRead,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
async def read_workspace_universe(
    workspace_id: UUID,
    universe_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> UniverseRead:
    await resolve_workspace_access(
        session, principal, workspace_id, ALL_ORGANIZATION_ROLES
    )
    return await get_universe(session, workspace_id, universe_id)
