"""Universe export and import API routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal
from app.auth.principal import Principal
from app.authz.catalog import PermissionKey
from app.authz.service import resolve_universe_access, resolve_workspace_access
from app.core.errors import AppError
from app.db.session import get_db_session
from app.schemas.architect import ImportReport, ImportResult, UniverseExportDocument
from app.schemas.common import API_ERROR_RESPONSES
from app.universe.transfer_service import export_universe, import_universe

router = APIRouter(tags=["transfer"], responses=API_ERROR_RESPONSES)

MAX_IMPORT_BYTES = 5 * 1024 * 1024


@router.get("/universes/{universe_id}/export")
async def get_universe_export(
    universe_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    doc = await export_universe(session, access.universe)
    return Response(
        content=doc.model_dump_json(indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="narrato-universe-{access.universe.slug}.json"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post(
    "/workspaces/{workspace_id}/universes/import",
    response_model=ImportResult | ImportReport,
)
async def post_universe_import(
    workspace_id: UUID,
    request: Request,
    payload: UniverseExportDocument,
    dry_run: bool = Query(default=False),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > MAX_IMPORT_BYTES:
        raise AppError("payload_too_large", "Import document exceeds 5 MiB limit", 413)
    access = await resolve_workspace_access(
        session, principal, workspace_id, PermissionKey.UNIVERSES_CREATE
    )
    can_approve = PermissionKey.CONTENT_APPROVE.value in access.permissions
    result = await import_universe(
        session,
        principal=principal,
        access=access,
        doc=payload,
        dry_run=dry_run,
        can_approve=can_approve,
    )
    code = status.HTTP_200_OK if dry_run else status.HTTP_201_CREATED
    return JSONResponse(status_code=code, content=result.model_dump(mode="json"))
