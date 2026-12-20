"""Universe Architect API: universe detail/settings, entities, relationships, versions, timeline, graph, insights."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal
from app.auth.principal import Principal
from app.authz.catalog import PermissionKey
from app.authz.service import resolve_universe_access
from app.db.session import get_db_session
from app.models.enums import CanonStatus, EntityType
from app.schemas.architect import (
    EntityCreate,
    EntityDetail,
    EntityRead,
    EntityUpdate,
    GraphResponse,
    InsightsResponse,
    RelationshipCreate,
    RelationshipRead,
    RelationshipTypeRead,
    RelationshipUpdate,
    TimelineResponse,
    UniverseDetail,
    UniverseSettingsRead,
    UniverseSettingsWrite,
    UniverseUpdate,
    VersionRead,
)
from app.schemas.common import API_ERROR_RESPONSES, Page
from app.services.universe_service import (
    get_universe_detail,
    update_universe,
    update_universe_settings,
)
from app.universe.queries import (
    get_entity_detail,
    get_graph,
    get_insights,
    get_timeline,
    list_entities,
    list_relationships,
    search_entities,
    to_relationship_read,
)
from app.universe.relationship_types import RELATIONSHIP_TYPES
from app.universe.service import (
    create_entity,
    create_relationship,
    delete_entity,
    delete_relationship,
    get_entity,
    read_versions,
    restore_entity,
    revert_entity,
    to_entity_read,
    update_entity,
    update_relationship,
)

router = APIRouter(tags=["architect"], responses=API_ERROR_RESPONSES)


@router.get("/relationship-types", response_model=list[RelationshipTypeRead])
async def read_relationship_types(
    _: Principal = Depends(get_principal),
) -> list[RelationshipTypeRead]:
    return [
        RelationshipTypeRead(
            key=spec.key,
            label=spec.label,
            inverse_label=spec.inverse_label,
            directional=spec.directional,
            requires_label=spec.requires_label,
            source_types=(
                sorted(t.value for t in spec.source_types)
                if spec.source_types
                else None
            ),
            target_types=(
                sorted(t.value for t in spec.target_types)
                if spec.target_types
                else None
            ),
        )
        for spec in RELATIONSHIP_TYPES.values()
    ]


@router.get("/universes/{universe_id}", response_model=UniverseDetail)
async def read_universe_detail(
    universe_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> UniverseDetail:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    return await get_universe_detail(session, access.universe)


@router.patch("/universes/{universe_id}", response_model=UniverseDetail)
async def patch_universe(
    universe_id: UUID,
    payload: UniverseUpdate,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> UniverseDetail:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    return await update_universe(
        session,
        universe=access.universe,
        payload=payload,
        actor_user_id=principal.user_id,
    )


@router.put("/universes/{universe_id}/settings", response_model=UniverseSettingsRead)
async def put_universe_settings(
    universe_id: UUID,
    payload: UniverseSettingsWrite,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> UniverseSettingsRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    return await update_universe_settings(
        session,
        universe=access.universe,
        payload=payload,
        actor_user_id=principal.user_id,
    )


@router.get("/universes/{universe_id}/entities", response_model=Page[EntityRead])
async def read_entities(
    universe_id: UUID,
    entity_type: EntityType | None = Query(default=None, alias="type"),
    parent_id: UUID | None = Query(default=None),
    q: str | None = Query(default=None),
    canon_status: CanonStatus | None = Query(default=None),
    include_deleted: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> Page[EntityRead]:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    items, total = await list_entities(
        session,
        access.universe.id,
        entity_type=entity_type,
        parent_id=parent_id,
        q=q,
        canon_status=canon_status,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )
    return Page[EntityRead](items=items, total=total, limit=limit, offset=offset)


@router.post(
    "/universes/{universe_id}/entities",
    response_model=EntityRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_entity(
    universe_id: UUID,
    payload: EntityCreate,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> EntityRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    can_approve = (
        PermissionKey.CONTENT_APPROVE.value in access.workspace_access.permissions
    )
    entity = await create_entity(
        session,
        universe=access.universe,
        payload=payload,
        actor_user_id=principal.user_id,
        can_approve=can_approve,
    )
    await session.commit()
    await session.refresh(entity)
    return to_entity_read(entity)


@router.get(
    "/universes/{universe_id}/entities/{entity_id}", response_model=EntityDetail
)
async def read_entity_detail(
    universe_id: UUID,
    entity_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> EntityDetail:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    return await get_entity_detail(session, access.universe.id, entity_id)


@router.patch(
    "/universes/{universe_id}/entities/{entity_id}", response_model=EntityRead
)
async def patch_entity(
    universe_id: UUID,
    entity_id: UUID,
    payload: EntityUpdate,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> EntityRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    can_approve = (
        PermissionKey.CONTENT_APPROVE.value in access.workspace_access.permissions
    )
    entity = await update_entity(
        session,
        universe=access.universe,
        entity_id=entity_id,
        payload=payload,
        actor_user_id=principal.user_id,
        can_approve=can_approve,
    )
    await session.commit()
    await session.refresh(entity)
    return to_entity_read(entity)


@router.delete(
    "/universes/{universe_id}/entities/{entity_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_entity(
    universe_id: UUID,
    entity_id: UUID,
    cascade: bool = Query(default=False),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    await delete_entity(
        session,
        universe=access.universe,
        entity_id=entity_id,
        cascade=cascade,
        actor_user_id=principal.user_id,
    )
    await session.commit()


@router.post(
    "/universes/{universe_id}/entities/{entity_id}/restore", response_model=EntityRead
)
async def post_restore_entity(
    universe_id: UUID,
    entity_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> EntityRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    entity = await restore_entity(
        session,
        universe=access.universe,
        entity_id=entity_id,
        actor_user_id=principal.user_id,
    )
    await session.commit()
    await session.refresh(entity)
    return to_entity_read(entity)


@router.get(
    "/universes/{universe_id}/entities/{entity_id}/versions",
    response_model=list[VersionRead],
)
async def read_entity_versions(
    universe_id: UUID,
    entity_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[VersionRead]:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    await get_entity(session, access.universe.id, entity_id, include_deleted=True)
    rows = await read_versions(session, access.universe.id, entity_id=entity_id)
    return [
        VersionRead(
            id=r.id,
            version=r.version,
            operation=r.operation,
            snapshot=r.snapshot,
            changed_fields=r.changed_fields or [],
            actor_user_id=r.actor_user_id,
            source=r.source,
            suggestion_id=r.suggestion_id,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post(
    "/universes/{universe_id}/entities/{entity_id}/versions/{version}/revert",
    response_model=EntityRead,
)
async def post_revert_entity(
    universe_id: UUID,
    entity_id: UUID,
    version: int,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> EntityRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    can_approve = (
        PermissionKey.CONTENT_APPROVE.value in access.workspace_access.permissions
    )
    entity = await revert_entity(
        session,
        universe=access.universe,
        entity_id=entity_id,
        target_version=version,
        actor_user_id=principal.user_id,
        can_approve=can_approve,
    )
    await session.commit()
    await session.refresh(entity)
    return to_entity_read(entity)


@router.get("/universes/{universe_id}/search", response_model=list[EntityRead])
async def read_search(
    universe_id: UUID,
    q: str = Query(default=""),
    types: str | None = Query(default=None),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[EntityRead]:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    parsed_types = (
        [EntityType(t.strip()) for t in types.split(",") if t.strip()]
        if types
        else None
    )
    return await search_entities(session, access.universe.id, q=q, types=parsed_types)


@router.get(
    "/universes/{universe_id}/relationships", response_model=Page[RelationshipRead]
)
async def read_relationships(
    universe_id: UUID,
    entity_id: UUID | None = Query(default=None),
    relationship_type: str | None = Query(default=None, alias="type"),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> Page[RelationshipRead]:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    items, total = await list_relationships(
        session,
        access.universe.id,
        entity_id=entity_id,
        relationship_type=relationship_type,
        limit=limit,
        offset=offset,
    )
    return Page[RelationshipRead](items=items, total=total, limit=limit, offset=offset)


@router.post(
    "/universes/{universe_id}/relationships",
    response_model=RelationshipRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_relationship(
    universe_id: UUID,
    payload: RelationshipCreate,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> RelationshipRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    can_approve = (
        PermissionKey.CONTENT_APPROVE.value in access.workspace_access.permissions
    )
    rel = await create_relationship(
        session,
        universe=access.universe,
        payload=payload,
        actor_user_id=principal.user_id,
        can_approve=can_approve,
    )
    await session.commit()
    await session.refresh(rel)
    src = await get_entity(session, access.universe.id, rel.source_entity_id)
    tgt = await get_entity(session, access.universe.id, rel.target_entity_id)
    return to_relationship_read(rel, src, tgt)


@router.patch(
    "/universes/{universe_id}/relationships/{relationship_id}",
    response_model=RelationshipRead,
)
async def patch_relationship(
    universe_id: UUID,
    relationship_id: UUID,
    payload: RelationshipUpdate,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> RelationshipRead:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    can_approve = (
        PermissionKey.CONTENT_APPROVE.value in access.workspace_access.permissions
    )
    rel = await update_relationship(
        session,
        universe=access.universe,
        relationship_id=relationship_id,
        payload=payload,
        actor_user_id=principal.user_id,
        can_approve=can_approve,
    )
    await session.commit()
    await session.refresh(rel)
    src = await get_entity(session, access.universe.id, rel.source_entity_id)
    tgt = await get_entity(session, access.universe.id, rel.target_entity_id)
    return to_relationship_read(rel, src, tgt)


@router.delete(
    "/universes/{universe_id}/relationships/{relationship_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_relationship(
    universe_id: UUID,
    relationship_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.CONTENT_EDIT
    )
    await delete_relationship(
        session,
        universe=access.universe,
        relationship_id=relationship_id,
        actor_user_id=principal.user_id,
    )
    await session.commit()


@router.get(
    "/universes/{universe_id}/relationships/{relationship_id}/versions",
    response_model=list[VersionRead],
)
async def read_relationship_versions(
    universe_id: UUID,
    relationship_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[VersionRead]:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    rows = await read_versions(
        session, access.universe.id, relationship_id=relationship_id
    )
    return [
        VersionRead(
            id=r.id,
            version=r.version,
            operation=r.operation,
            snapshot=r.snapshot,
            changed_fields=r.changed_fields or [],
            actor_user_id=r.actor_user_id,
            source=r.source,
            suggestion_id=r.suggestion_id,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/universes/{universe_id}/timeline", response_model=TimelineResponse)
async def read_timeline(
    universe_id: UUID,
    period_id: UUID | None = Query(default=None),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> TimelineResponse:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    return await get_timeline(session, access.universe, period_id=period_id)


@router.get("/universes/{universe_id}/graph", response_model=GraphResponse)
async def read_graph(
    universe_id: UUID,
    types: str | None = Query(default=None),
    include_isolated: bool = Query(default=True),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> GraphResponse:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    parsed_types = (
        [EntityType(t.strip()) for t in types.split(",") if t.strip()]
        if types
        else None
    )
    return await get_graph(
        session,
        access.universe.id,
        types=parsed_types,
        include_isolated=include_isolated,
    )


@router.get("/universes/{universe_id}/insights", response_model=InsightsResponse)
async def read_insights(
    universe_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> InsightsResponse:
    access = await resolve_universe_access(
        session, principal, universe_id, PermissionKey.UNIVERSES_READ
    )
    return await get_insights(session, access.universe.id)
