"""Living Atlas API routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal
from app.auth.principal import Principal
from app.authz.catalog import PermissionKey
from app.authz.service import resolve_universe_access
from app.db.session import get_db_session
from app.schemas.architect import (
    AtlasFeatureRead,
    AtlasFeatureWrite,
    AtlasLayerRead,
    AtlasLayerWrite,
    AtlasMapCreate,
    AtlasMapDetail,
    AtlasMapRead,
    AtlasMapUpdate,
)
from app.schemas.common import API_ERROR_RESPONSES
from app.universe.atlas_service import (
    create_layer,
    create_map,
    delete_feature,
    delete_layer,
    delete_map,
    get_map_detail,
    list_maps,
    update_layer,
    update_map,
    upsert_feature,
)

router = APIRouter(tags=["atlas"], responses=API_ERROR_RESPONSES)


@router.get("/universes/{universe_id}/atlas/maps", response_model=list[AtlasMapRead])
async def read_maps(
    universe_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[AtlasMapRead]:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    return await list_maps(session, access.universe.id)


@router.post(
    "/universes/{universe_id}/atlas/maps",
    response_model=AtlasMapDetail,
    status_code=status.HTTP_201_CREATED,
)
async def post_map(
    universe_id: UUID,
    payload: AtlasMapCreate,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> AtlasMapDetail:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    return await create_map(
        session,
        universe=access.universe,
        payload=payload,
        actor_user_id=principal.user_id,
    )


@router.get(
    "/universes/{universe_id}/atlas/maps/{map_id}", response_model=AtlasMapDetail
)
async def read_map_detail(
    universe_id: UUID,
    map_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> AtlasMapDetail:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    return await get_map_detail(session, access.universe.id, map_id)


@router.patch(
    "/universes/{universe_id}/atlas/maps/{map_id}", response_model=AtlasMapDetail
)
async def patch_map(
    universe_id: UUID,
    map_id: UUID,
    payload: AtlasMapUpdate,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> AtlasMapDetail:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    return await update_map(
        session,
        universe=access.universe,
        map_id=map_id,
        payload=payload,
        actor_user_id=principal.user_id,
    )


@router.delete(
    "/universes/{universe_id}/atlas/maps/{map_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_map(
    universe_id: UUID,
    map_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    await delete_map(session, universe=access.universe, map_id=map_id)


@router.post(
    "/universes/{universe_id}/atlas/maps/{map_id}/layers",
    response_model=AtlasLayerRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_layer(
    universe_id: UUID,
    map_id: UUID,
    payload: AtlasLayerWrite,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> AtlasLayerRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    return await create_layer(
        session, universe=access.universe, map_id=map_id, payload=payload
    )


@router.patch(
    "/universes/{universe_id}/atlas/maps/{map_id}/layers/{layer_id}",
    response_model=AtlasLayerRead,
)
async def patch_layer(
    universe_id: UUID,
    map_id: UUID,
    layer_id: UUID,
    payload: AtlasLayerWrite,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> AtlasLayerRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    return await update_layer(
        session,
        universe=access.universe,
        map_id=map_id,
        layer_id=layer_id,
        payload=payload,
    )


@router.delete(
    "/universes/{universe_id}/atlas/maps/{map_id}/layers/{layer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_layer(
    universe_id: UUID,
    map_id: UUID,
    layer_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    await delete_layer(
        session, universe=access.universe, map_id=map_id, layer_id=layer_id
    )


@router.put(
    "/universes/{universe_id}/atlas/maps/{map_id}/features/{entity_id}",
    response_model=AtlasFeatureRead,
)
async def put_feature(
    universe_id: UUID,
    map_id: UUID,
    entity_id: UUID,
    payload: AtlasFeatureWrite,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> AtlasFeatureRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    return await upsert_feature(
        session,
        universe=access.universe,
        map_id=map_id,
        entity_id=entity_id,
        payload=payload,
        actor_user_id=principal.user_id,
    )


@router.delete(
    "/universes/{universe_id}/atlas/maps/{map_id}/features/{entity_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_feature(
    universe_id: UUID,
    map_id: UUID,
    entity_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    await delete_feature(
        session, universe=access.universe, map_id=map_id, entity_id=entity_id
    )
