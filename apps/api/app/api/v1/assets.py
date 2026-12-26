import asyncio

"""Universe assets API routes."""

from urllib.parse import quote
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal
from app.auth.principal import Principal
from app.auth.rate_limit import rate_limit_key
from app.authz.catalog import PermissionKey
from app.authz.service import require, resolve_universe_access
from app.core.errors import AppError
from app.db.session import get_db_session
from app.models.enums import AssetKind
from app.schemas.architect import AssetRead, AssetUpdate
from app.schemas.common import API_ERROR_RESPONSES
from app.universe.asset_service import (
    delete_asset,
    get_asset,
    list_assets,
    update_asset,
    upload_asset,
    upload_limit,
)

router = APIRouter(tags=["assets"], responses=API_ERROR_RESPONSES)


@router.get("/universes/{universe_id}/assets", response_model=list[AssetRead])
async def read_assets(
    universe_id: UUID,
    entity_id: UUID | None = Query(default=None),
    kind: AssetKind | None = Query(default=None),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[AssetRead]:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    require(access.workspace_access, PermissionKey.ASSETS_READ)
    return await list_assets(
        session, access.universe.id, entity_id=entity_id, kind=kind
    )


@router.post(
    "/universes/{universe_id}/assets",
    response_model=AssetRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_asset(
    universe_id: UUID,
    request: Request,
    file: UploadFile = File(...),
    kind: AssetKind = Form(default=AssetKind.OTHER),
    title: str | None = Form(default=None),
    description: str | None = Form(default=None),
    entity_id: UUID | None = Form(default=None),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> AssetRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.ASSETS_UPLOAD
    )
    limiter = request.app.state.rate_limiter
    limit_res = await limiter.hit(
        rate_limit_key("asset_upload", str(principal.user_id)), 60, 3600
    )
    if not limit_res.allowed:
        raise AppError(
            "rate_limited",
            "Too many asset uploads; please try again later",
            429,
            headers={"Retry-After": str(limit_res.retry_after_s)},
        )
    declared = file.content_type or "application/octet-stream"
    data = await file.read(upload_limit(declared) + 1)
    return await upload_asset(
        session,
        storage=request.app.state.storage,
        universe=access.universe,
        data=data,
        filename=file.filename,
        content_type=declared,
        kind=kind,
        title=title,
        description=description,
        entity_id=entity_id,
        actor_user_id=principal.user_id,
    )


@router.get("/universes/{universe_id}/assets/{asset_id}", response_model=AssetRead)
async def read_asset_metadata(
    universe_id: UUID,
    asset_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> AssetRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    require(access.workspace_access, PermissionKey.ASSETS_READ)
    asset = await get_asset(session, access.universe.id, asset_id)
    return AssetRead(
        id=asset.id,
        universe_id=asset.universe_id,
        entity_id=asset.entity_id,
        kind=asset.kind,
        title=asset.title,
        description=asset.description,
        original_filename=asset.original_filename,
        content_type=asset.content_type,
        size_bytes=asset.size_bytes,
        uploaded_by_user_id=asset.uploaded_by_user_id,
        created_at=asset.created_at,
        updated_at=asset.updated_at,
    )


@router.get("/universes/{universe_id}/assets/{asset_id}/content")
async def read_asset_content(
    universe_id: UUID,
    asset_id: UUID,
    request: Request,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    require(access.workspace_access, PermissionKey.ASSETS_READ)
    asset = await get_asset(session, access.universe.id, asset_id)
    data = await asyncio.to_thread(request.app.state.storage.get, asset.storage_key)
    headers = {
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
    }
    if not asset.content_type.startswith("image/"):
        headers["Content-Disposition"] = (
            f"attachment; filename*=UTF-8''{quote(asset.original_filename)}"
        )
    return Response(content=data, media_type=asset.content_type, headers=headers)


@router.patch("/universes/{universe_id}/assets/{asset_id}", response_model=AssetRead)
async def patch_asset(
    universe_id: UUID,
    asset_id: UUID,
    payload: AssetUpdate,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> AssetRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.ASSETS_UPLOAD
    )
    return await update_asset(
        session, universe=access.universe, asset_id=asset_id, payload=payload
    )


@router.delete(
    "/universes/{universe_id}/assets/{asset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_asset(
    universe_id: UUID,
    asset_id: UUID,
    request: Request,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.ASSETS_UPLOAD
    )
    can_manage = (
        PermissionKey.UNIVERSES_MANAGE.value in access.workspace_access.permissions
    )
    await delete_asset(
        session,
        storage=request.app.state.storage,
        universe=access.universe,
        asset_id=asset_id,
        actor_user_id=principal.user_id,
        can_manage=can_manage,
    )
