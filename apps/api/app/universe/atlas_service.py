"""Living Atlas service: maps, layers, features, and mapped routes."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ConflictError, NotFoundError
from app.models.architect import (
    AtlasFeature,
    AtlasLayer,
    AtlasMap,
    EntityRelationship,
    UniverseAsset,
    UniverseEntity,
)
from app.models.enums import AssetKind, AtlasGeometryType, AtlasLayerKind, EntityType
from app.models.universe import Universe
from app.schemas.architect import (
    AtlasFeatureRead,
    AtlasFeatureWrite,
    AtlasLayerRead,
    AtlasLayerWrite,
    AtlasMapCreate,
    AtlasMapDetail,
    AtlasMapRead,
    AtlasMapUpdate,
    AtlasRouteRead,
)
from app.services.audit_service import record_event
from app.universe.entity_types import ATLAS_FEATURE_TYPES
from app.universe.service import get_entity


def _map_read(atlas_map: AtlasMap) -> AtlasMapRead:
    return AtlasMapRead(
        id=atlas_map.id,
        universe_id=atlas_map.universe_id,
        world_entity_id=atlas_map.world_entity_id,
        name=atlas_map.name,
        width=float(atlas_map.width),
        height=float(atlas_map.height),
        unit_label=atlas_map.unit_label,
        background_asset_id=atlas_map.background_asset_id,
        version=atlas_map.version,
        created_at=atlas_map.created_at,
        updated_at=atlas_map.updated_at,
    )


def _layer_read(layer: AtlasLayer) -> AtlasLayerRead:
    return AtlasLayerRead(
        id=layer.id,
        map_id=layer.map_id,
        name=layer.name,
        kind=layer.kind,
        color=layer.color,
        sort_order=layer.sort_order,
        is_visible_default=layer.is_visible_default,
        created_at=layer.created_at,
        updated_at=layer.updated_at,
    )


async def list_maps(session: AsyncSession, universe_id: UUID) -> list[AtlasMapRead]:
    rows = await session.scalars(
        select(AtlasMap)
        .where(AtlasMap.universe_id == universe_id)
        .order_by(AtlasMap.created_at.asc())
    )
    return [_map_read(row) for row in rows]


async def create_map(
    session: AsyncSession,
    *,
    universe: Universe,
    payload: AtlasMapCreate,
    actor_user_id: UUID | None,
) -> AtlasMapDetail:
    world = await get_entity(session, universe.id, payload.world_entity_id)
    if world.entity_type != EntityType.WORLD:
        raise AppError(
            "invalid_world_entity", "An atlas map must belong to a world entity", 422
        )
    existing = await session.scalar(
        select(AtlasMap.id).where(
            AtlasMap.universe_id == universe.id,
            AtlasMap.world_entity_id == world.id,
        )
    )
    if existing is not None:
        raise ConflictError("map_exists", "This world already has an atlas map")

    atlas_map = AtlasMap(
        organization_id=universe.organization_id,
        universe_id=universe.id,
        world_entity_id=world.id,
        name=payload.name,
        width=payload.width,
        height=payload.height,
        unit_label=payload.unit_label,
        version=1,
    )
    session.add(atlas_map)
    await session.flush()

    default_layers = [
        AtlasLayer(
            organization_id=universe.organization_id,
            universe_id=universe.id,
            map_id=atlas_map.id,
            name="Political",
            kind=AtlasLayerKind.POLITICAL,
            color="#8fb4ff",
            sort_order=0,
            is_visible_default=True,
        ),
        AtlasLayer(
            organization_id=universe.organization_id,
            universe_id=universe.id,
            map_id=atlas_map.id,
            name="Physical",
            kind=AtlasLayerKind.PHYSICAL,
            color="#7bd9b0",
            sort_order=1,
            is_visible_default=True,
        ),
    ]
    session.add_all(default_layers)
    record_event(
        session,
        organization_id=universe.organization_id,
        workspace_id=universe.workspace_id,
        actor_user_id=actor_user_id,
        action="atlas.map_created",
        target_type="atlas_map",
        target_id=atlas_map.id,
        metadata={"universe_id": str(universe.id), "name": atlas_map.name},
    )
    await session.commit()
    return await get_map_detail(session, universe.id, atlas_map.id)


async def get_map(
    session: AsyncSession, universe_id: UUID, map_id: UUID, *, lock: bool = False
) -> AtlasMap:
    query = select(AtlasMap).where(
        AtlasMap.id == map_id, AtlasMap.universe_id == universe_id
    )
    if lock:
        query = query.with_for_update()
    atlas_map = await session.scalar(query)
    if atlas_map is None:
        raise NotFoundError("map_not_found", "Atlas map not found")
    return atlas_map


async def get_map_detail(
    session: AsyncSession, universe_id: UUID, map_id: UUID
) -> AtlasMapDetail:
    atlas_map = await get_map(session, universe_id, map_id)
    layers = list(
        await session.scalars(
            select(AtlasLayer)
            .where(AtlasLayer.map_id == atlas_map.id)
            .order_by(AtlasLayer.sort_order.asc(), AtlasLayer.created_at.asc())
        )
    )
    feature_rows = await session.execute(
        select(AtlasFeature, UniverseEntity)
        .join(UniverseEntity, UniverseEntity.id == AtlasFeature.entity_id)
        .where(
            AtlasFeature.map_id == atlas_map.id,
            UniverseEntity.deleted_at.is_(None),
        )
    )
    features: list[AtlasFeatureRead] = []
    point_entity_ids: set[UUID] = set()
    for feature, entity in feature_rows:
        if feature.geometry_type == AtlasGeometryType.POINT:
            point_entity_ids.add(entity.id)
        features.append(
            AtlasFeatureRead(
                entity_id=feature.entity_id,
                layer_id=feature.layer_id,
                geometry_type=feature.geometry_type,
                coordinates=feature.coordinates,
                label_override=feature.label_override,
                style=feature.style or {},
                entity_name=entity.name,
                entity_type=entity.entity_type,
                entity_summary=entity.summary,
                canon_status=entity.canon_status,
            )
        )

    routes: list[AtlasRouteRead] = []
    if len(point_entity_ids) >= 2:
        route_rows = await session.scalars(
            select(EntityRelationship).where(
                EntityRelationship.universe_id == universe_id,
                EntityRelationship.deleted_at.is_(None),
                EntityRelationship.relationship_type == "route",
                EntityRelationship.source_entity_id.in_(point_entity_ids),
                EntityRelationship.target_entity_id.in_(point_entity_ids),
            )
        )
        routes = [
            AtlasRouteRead(
                relationship_id=rel.id,
                source_entity_id=rel.source_entity_id,
                target_entity_id=rel.target_entity_id,
                label=rel.label,
            )
            for rel in route_rows
        ]

    return AtlasMapDetail(
        **_map_read(atlas_map).model_dump(),
        layers=[_layer_read(layer) for layer in layers],
        features=features,
        routes=routes,
    )


async def update_map(
    session: AsyncSession,
    *,
    universe: Universe,
    map_id: UUID,
    payload: AtlasMapUpdate,
    actor_user_id: UUID | None,
) -> AtlasMapDetail:
    atlas_map = await get_map(session, universe.id, map_id, lock=True)
    if atlas_map.version != payload.expected_version:
        raise ConflictError(
            "version_conflict",
            f"Map is at version {atlas_map.version}; reload and retry",
        )
    if payload.set_background:
        if payload.background_asset_id is None:
            atlas_map.background_asset_id = None
        else:
            asset = await session.scalar(
                select(UniverseAsset).where(
                    UniverseAsset.id == payload.background_asset_id,
                    UniverseAsset.universe_id == universe.id,
                    UniverseAsset.deleted_at.is_(None),
                )
            )
            if asset is None or asset.kind != AssetKind.MAP_ILLUSTRATION:
                raise AppError(
                    "invalid_background_asset",
                    "Background must be a map_illustration asset in this universe",
                    422,
                )
            atlas_map.background_asset_id = asset.id
    for field in ("name", "width", "height", "unit_label"):
        value = getattr(payload, field)
        if value is not None:
            setattr(atlas_map, field, value)
    atlas_map.version += 1
    await session.commit()
    return await get_map_detail(session, universe.id, atlas_map.id)


async def delete_map(
    session: AsyncSession,
    *,
    universe: Universe,
    map_id: UUID,
) -> None:
    atlas_map = await get_map(session, universe.id, map_id, lock=True)
    await session.delete(atlas_map)
    await session.commit()


async def create_layer(
    session: AsyncSession,
    *,
    universe: Universe,
    map_id: UUID,
    payload: AtlasLayerWrite,
) -> AtlasLayerRead:
    atlas_map = await get_map(session, universe.id, map_id, lock=True)
    dup = await session.scalar(
        select(AtlasLayer.id).where(
            AtlasLayer.map_id == atlas_map.id, AtlasLayer.name == payload.name
        )
    )
    if dup is not None:
        raise ConflictError("layer_name_taken", "A layer with this name already exists")
    layer = AtlasLayer(
        organization_id=universe.organization_id,
        universe_id=universe.id,
        map_id=atlas_map.id,
        name=payload.name,
        kind=payload.kind,
        color=payload.color,
        sort_order=payload.sort_order,
        is_visible_default=payload.is_visible_default,
    )
    session.add(layer)
    atlas_map.version += 1
    await session.commit()
    await session.refresh(layer)
    return _layer_read(layer)


async def update_layer(
    session: AsyncSession,
    *,
    universe: Universe,
    map_id: UUID,
    layer_id: UUID,
    payload: AtlasLayerWrite,
) -> AtlasLayerRead:
    atlas_map = await get_map(session, universe.id, map_id, lock=True)
    layer = await session.scalar(
        select(AtlasLayer).where(
            AtlasLayer.id == layer_id, AtlasLayer.map_id == atlas_map.id
        )
    )
    if layer is None:
        raise NotFoundError("layer_not_found", "Atlas layer not found")
    for field in ("name", "kind", "color", "sort_order", "is_visible_default"):
        setattr(layer, field, getattr(payload, field))
    atlas_map.version += 1
    await session.commit()
    await session.refresh(layer)
    return _layer_read(layer)


async def delete_layer(
    session: AsyncSession,
    *,
    universe: Universe,
    map_id: UUID,
    layer_id: UUID,
) -> None:
    atlas_map = await get_map(session, universe.id, map_id, lock=True)
    layer = await session.scalar(
        select(AtlasLayer).where(
            AtlasLayer.id == layer_id, AtlasLayer.map_id == atlas_map.id
        )
    )
    if layer is None:
        raise NotFoundError("layer_not_found", "Atlas layer not found")
    await session.delete(layer)
    atlas_map.version += 1
    await session.commit()


async def _root_world_id(
    session: AsyncSession, universe_id: UUID, entity: UniverseEntity
) -> UUID | None:
    current: UniverseEntity | None = entity
    seen: set[UUID] = set()
    while current is not None and current.id not in seen:
        seen.add(current.id)
        if current.entity_type == EntityType.WORLD:
            return current.id
        if current.parent_id is None:
            return None
        current = await session.scalar(
            select(UniverseEntity).where(
                UniverseEntity.id == current.parent_id,
                UniverseEntity.universe_id == universe_id,
            )
        )
    return None


def _check_bounds(
    geometry_type: AtlasGeometryType,
    coordinates: list[Any],
    width: float,
    height: float,
) -> None:
    points = [coordinates] if geometry_type == AtlasGeometryType.POINT else coordinates
    for x, y in points:
        if x < 0 or x > width or y < 0 or y > height:
            raise AppError(
                "coordinates_out_of_bounds",
                f"Coordinates must lie within [0, {width}] x [0, {height}]",
                422,
            )


async def upsert_feature(
    session: AsyncSession,
    *,
    universe: Universe,
    map_id: UUID,
    entity_id: UUID,
    payload: AtlasFeatureWrite,
    actor_user_id: UUID | None,
) -> AtlasFeatureRead:
    atlas_map = await get_map(session, universe.id, map_id, lock=True)
    entity = await get_entity(session, universe.id, entity_id)
    if entity.entity_type not in ATLAS_FEATURE_TYPES:
        raise AppError(
            "invalid_atlas_entity",
            f"A {entity.entity_type.value} cannot be placed on the Living Atlas",
            422,
        )
    root_world = await _root_world_id(session, universe.id, entity)
    if root_world is not None and root_world != atlas_map.world_entity_id:
        raise AppError(
            "entity_not_on_map",
            "This entity belongs to a different world than this atlas map",
            422,
        )
    layer = await session.scalar(
        select(AtlasLayer).where(
            AtlasLayer.id == payload.layer_id, AtlasLayer.map_id == atlas_map.id
        )
    )
    if layer is None:
        raise AppError("invalid_layer", "Atlas layer not found on this map", 422)

    _check_bounds(
        payload.geometry_type,
        payload.coordinates,
        float(atlas_map.width),
        float(atlas_map.height),
    )

    feature = await session.scalar(
        select(AtlasFeature).where(
            AtlasFeature.map_id == atlas_map.id,
            AtlasFeature.entity_id == entity.id,
        )
    )
    if feature is None:
        feature = AtlasFeature(
            organization_id=universe.organization_id,
            universe_id=universe.id,
            map_id=atlas_map.id,
            layer_id=layer.id,
            entity_id=entity.id,
            geometry_type=payload.geometry_type,
            coordinates=payload.coordinates,
            label_override=payload.label_override,
            style=payload.style,
        )
        session.add(feature)
    else:
        feature.layer_id = layer.id
        feature.geometry_type = payload.geometry_type
        feature.coordinates = payload.coordinates
        feature.label_override = payload.label_override
        feature.style = payload.style

    atlas_map.version += 1
    record_event(
        session,
        organization_id=universe.organization_id,
        workspace_id=universe.workspace_id,
        actor_user_id=actor_user_id,
        action="atlas.feature_saved",
        target_type="entity",
        target_id=entity.id,
        metadata={
            "universe_id": str(universe.id),
            "map_id": str(atlas_map.id),
            "name": entity.name,
        },
    )
    await session.commit()
    return AtlasFeatureRead(
        entity_id=feature.entity_id,
        layer_id=feature.layer_id,
        geometry_type=feature.geometry_type,
        coordinates=feature.coordinates,
        label_override=feature.label_override,
        style=feature.style or {},
        entity_name=entity.name,
        entity_type=entity.entity_type,
        entity_summary=entity.summary,
        canon_status=entity.canon_status,
    )


async def delete_feature(
    session: AsyncSession,
    *,
    universe: Universe,
    map_id: UUID,
    entity_id: UUID,
) -> None:
    atlas_map = await get_map(session, universe.id, map_id, lock=True)
    feature = await session.scalar(
        select(AtlasFeature).where(
            AtlasFeature.map_id == atlas_map.id,
            AtlasFeature.entity_id == entity_id,
        )
    )
    if feature is None:
        raise NotFoundError("feature_not_found", "Atlas feature not found")
    await session.delete(feature)
    atlas_map.version += 1
    await session.commit()
