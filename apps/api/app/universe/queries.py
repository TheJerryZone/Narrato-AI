"""Read queries for entities, relationships, timeline, graph, insights, and search."""

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.architect import (
    AtlasFeature,
    EntityRelationship,
    UniverseAsset,
    UniverseEntity,
    UniverseSettings,
)
from app.models.enums import CanonStatus, EntityType
from app.models.universe import Universe
from app.schemas.architect import (
    EntityDetail,
    EntityRead,
    EntityRelationshipRef,
    EntityStub,
    GraphEdge,
    GraphNode,
    GraphResponse,
    InsightsResponse,
    RelationshipRead,
    TimelineCalendar,
    TimelineEvent,
    TimelineResponse,
)
from app.universe.service import get_entity, to_entity_read, to_stub

MAX_GRAPH_NODES = 1500
MAX_GRAPH_EDGES = 4000


async def list_entities(
    session: AsyncSession,
    universe_id: UUID,
    *,
    entity_type: EntityType | None = None,
    parent_id: UUID | None = None,
    q: str | None = None,
    canon_status: CanonStatus | None = None,
    include_deleted: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[EntityRead], int]:
    base = select(UniverseEntity).where(UniverseEntity.universe_id == universe_id)
    if not include_deleted:
        base = base.where(UniverseEntity.deleted_at.is_(None))
    if entity_type is not None:
        base = base.where(UniverseEntity.entity_type == entity_type)
    if parent_id is not None:
        base = base.where(UniverseEntity.parent_id == parent_id)
    if canon_status is not None:
        base = base.where(UniverseEntity.canon_status == canon_status)
    if q:
        pattern = f"%{q.strip()}%"
        base = base.where(
            or_(
                UniverseEntity.name.ilike(pattern),
                UniverseEntity.summary.ilike(pattern),
            )
        )
    total = await session.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = await session.scalars(
        base.order_by(
            UniverseEntity.entity_type,
            UniverseEntity.sort_key.asc().nulls_last(),
            UniverseEntity.name.asc(),
        )
        .limit(limit)
        .offset(offset)
    )
    return [to_entity_read(row) for row in rows], total


async def get_entity_detail(
    session: AsyncSession, universe_id: UUID, entity_id: UUID
) -> EntityDetail:
    entity = await get_entity(session, universe_id, entity_id)
    parent: EntityStub | None = None
    if entity.parent_id is not None:
        parent_row = await session.scalar(
            select(UniverseEntity).where(
                UniverseEntity.id == entity.parent_id,
                UniverseEntity.universe_id == universe_id,
                UniverseEntity.deleted_at.is_(None),
            )
        )
        if parent_row is not None:
            parent = to_stub(parent_row)

    children_rows = await session.scalars(
        select(UniverseEntity)
        .where(
            UniverseEntity.universe_id == universe_id,
            UniverseEntity.parent_id == entity.id,
            UniverseEntity.deleted_at.is_(None),
        )
        .order_by(UniverseEntity.entity_type, UniverseEntity.name.asc())
        .limit(200)
    )
    children = [to_stub(row) for row in children_rows]

    rel_rows = list(
        await session.scalars(
            select(EntityRelationship)
            .where(
                EntityRelationship.universe_id == universe_id,
                EntityRelationship.deleted_at.is_(None),
                or_(
                    EntityRelationship.source_entity_id == entity.id,
                    EntityRelationship.target_entity_id == entity.id,
                ),
            )
            .order_by(EntityRelationship.created_at.desc())
        )
    )
    other_ids = {
        rel.target_entity_id
        if rel.source_entity_id == entity.id
        else rel.source_entity_id
        for rel in rel_rows
    }
    others: dict[UUID, UniverseEntity] = {}
    if other_ids:
        other_rows = await session.scalars(
            select(UniverseEntity).where(
                UniverseEntity.id.in_(other_ids),
                UniverseEntity.universe_id == universe_id,
                UniverseEntity.deleted_at.is_(None),
            )
        )
        others = {row.id: row for row in other_rows}

    relationships: list[EntityRelationshipRef] = []
    for rel in rel_rows:
        outgoing = rel.source_entity_id == entity.id
        other_id = rel.target_entity_id if outgoing else rel.source_entity_id
        other = others.get(other_id)
        if other is None:
            continue
        relationships.append(
            EntityRelationshipRef(
                id=rel.id,
                relationship_type=rel.relationship_type,
                label=rel.label,
                is_directional=rel.is_directional,
                canon_status=rel.canon_status,
                other=to_stub(other),
                outgoing=outgoing,
            )
        )

    map_ids = list(
        await session.scalars(
            select(AtlasFeature.map_id).where(
                AtlasFeature.universe_id == universe_id,
                AtlasFeature.entity_id == entity.id,
            )
        )
    )
    asset_count = (
        await session.scalar(
            select(func.count())
            .select_from(UniverseAsset)
            .where(
                UniverseAsset.universe_id == universe_id,
                UniverseAsset.entity_id == entity.id,
                UniverseAsset.deleted_at.is_(None),
            )
        )
        or 0
    )
    base = to_entity_read(entity)
    return EntityDetail(
        **base.model_dump(),
        parent=parent,
        children=children,
        relationships=relationships,
        atlas_feature_maps=map_ids,
        asset_count=asset_count,
    )


async def list_relationships(
    session: AsyncSession,
    universe_id: UUID,
    *,
    entity_id: UUID | None = None,
    relationship_type: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[RelationshipRead], int]:
    base = select(EntityRelationship).where(
        EntityRelationship.universe_id == universe_id,
        EntityRelationship.deleted_at.is_(None),
    )
    if entity_id is not None:
        base = base.where(
            or_(
                EntityRelationship.source_entity_id == entity_id,
                EntityRelationship.target_entity_id == entity_id,
            )
        )
    if relationship_type is not None:
        base = base.where(EntityRelationship.relationship_type == relationship_type)
    total = await session.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = list(
        await session.scalars(
            base.order_by(EntityRelationship.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    entity_ids = {
        eid for rel in rows for eid in (rel.source_entity_id, rel.target_entity_id)
    }
    entities: dict[UUID, UniverseEntity] = {}
    if entity_ids:
        entity_rows = await session.scalars(
            select(UniverseEntity).where(UniverseEntity.id.in_(entity_ids))
        )
        entities = {row.id: row for row in entity_rows}

    items: list[RelationshipRead] = []
    for rel in rows:
        src = entities.get(rel.source_entity_id)
        tgt = entities.get(rel.target_entity_id)
        if src is None or tgt is None:
            continue
        items.append(to_relationship_read(rel, src, tgt))
    return items, total


def to_relationship_read(
    rel: EntityRelationship, source: UniverseEntity, target: UniverseEntity
) -> RelationshipRead:
    return RelationshipRead(
        id=rel.id,
        universe_id=rel.universe_id,
        source=to_stub(source),
        target=to_stub(target),
        relationship_type=rel.relationship_type,
        label=rel.label,
        description=rel.description,
        is_directional=rel.is_directional,
        intensity=rel.intensity,
        canon_status=rel.canon_status,
        valid_from_sort_key=(
            float(rel.valid_from_sort_key)
            if rel.valid_from_sort_key is not None
            else None
        ),
        valid_to_sort_key=(
            float(rel.valid_to_sort_key) if rel.valid_to_sort_key is not None else None
        ),
        origin=rel.origin,
        version=rel.version,
        created_at=rel.created_at,
        updated_at=rel.updated_at,
    )


async def search_entities(
    session: AsyncSession,
    universe_id: UUID,
    *,
    q: str,
    types: list[EntityType] | None = None,
) -> list[EntityRead]:
    term = q.strip()
    if not term:
        return []
    query = select(UniverseEntity).where(
        UniverseEntity.universe_id == universe_id,
        UniverseEntity.deleted_at.is_(None),
    )
    if types:
        query = query.where(UniverseEntity.entity_type.in_(types))

    pattern = f"%{term}%"
    ts_vector = func.to_tsvector(
        "simple",
        UniverseEntity.name + " " + func.coalesce(UniverseEntity.summary, ""),
    )
    ts_query = func.plainto_tsquery("simple", term)
    rows = await session.scalars(
        query.where(
            or_(
                ts_vector.op("@@")(ts_query),
                UniverseEntity.name.ilike(pattern),
                UniverseEntity.summary.ilike(pattern),
            )
        )
        .order_by(func.ts_rank(ts_vector, ts_query).desc(), UniverseEntity.name.asc())
        .limit(30)
    )
    return [to_entity_read(row) for row in rows]


async def get_timeline(
    session: AsyncSession,
    universe: Universe,
    *,
    period_id: UUID | None = None,
) -> TimelineResponse:
    settings = await session.get(UniverseSettings, universe.id)
    calendar = TimelineCalendar(
        calendar_name=settings.calendar_name if settings else "Standard reckoning",
        time_unit_label=settings.time_unit_label if settings else "year",
        epoch_label=settings.epoch_label if settings else None,
    )
    periods_rows = await session.scalars(
        select(UniverseEntity)
        .where(
            UniverseEntity.universe_id == universe.id,
            UniverseEntity.entity_type == EntityType.HISTORICAL_PERIOD,
            UniverseEntity.deleted_at.is_(None),
        )
        .order_by(
            UniverseEntity.sort_key.asc().nulls_last(), UniverseEntity.created_at.asc()
        )
    )
    periods = [to_entity_read(row) for row in periods_rows]

    events_query = select(UniverseEntity).where(
        UniverseEntity.universe_id == universe.id,
        UniverseEntity.entity_type == EntityType.HISTORICAL_EVENT,
        UniverseEntity.deleted_at.is_(None),
    )
    if period_id is not None:
        events_query = events_query.where(UniverseEntity.parent_id == period_id)
    event_rows = list(
        await session.scalars(
            events_query.order_by(
                UniverseEntity.sort_key.asc().nulls_last(),
                UniverseEntity.created_at.asc(),
            )
        )
    )
    event_ids = [row.id for row in event_rows]
    related_map: dict[UUID, list[UUID]] = {eid: [] for eid in event_ids}
    if event_ids:
        rels = await session.scalars(
            select(EntityRelationship).where(
                EntityRelationship.universe_id == universe.id,
                EntityRelationship.deleted_at.is_(None),
                or_(
                    EntityRelationship.source_entity_id.in_(event_ids),
                    EntityRelationship.target_entity_id.in_(event_ids),
                ),
            )
        )
        for rel in rels:
            if rel.source_entity_id in related_map:
                related_map[rel.source_entity_id].append(rel.target_entity_id)
            if rel.target_entity_id in related_map:
                related_map[rel.target_entity_id].append(rel.source_entity_id)

    events = [
        TimelineEvent(
            **to_entity_read(row).model_dump(),
            related_entity_ids=list(dict.fromkeys(related_map.get(row.id, []))),
        )
        for row in event_rows
    ]
    return TimelineResponse(calendar=calendar, periods=periods, events=events)


async def get_graph(
    session: AsyncSession,
    universe_id: UUID,
    *,
    types: list[EntityType] | None = None,
    include_isolated: bool = True,
) -> GraphResponse:
    query = select(UniverseEntity).where(
        UniverseEntity.universe_id == universe_id,
        UniverseEntity.deleted_at.is_(None),
    )
    if types:
        query = query.where(UniverseEntity.entity_type.in_(types))
    entity_rows = list(
        await session.scalars(
            query.order_by(UniverseEntity.entity_type, UniverseEntity.name.asc()).limit(
                MAX_GRAPH_NODES + 1
            )
        )
    )
    truncated = len(entity_rows) > MAX_GRAPH_NODES
    if truncated:
        entity_rows = entity_rows[:MAX_GRAPH_NODES]

    node_ids = {row.id for row in entity_rows}
    rel_rows = list(
        await session.scalars(
            select(EntityRelationship)
            .where(
                EntityRelationship.universe_id == universe_id,
                EntityRelationship.deleted_at.is_(None),
                EntityRelationship.source_entity_id.in_(node_ids),
                EntityRelationship.target_entity_id.in_(node_ids),
            )
            .limit(MAX_GRAPH_EDGES + 1)
        )
    )
    if len(rel_rows) > MAX_GRAPH_EDGES:
        truncated = True
        rel_rows = rel_rows[:MAX_GRAPH_EDGES]

    edges: list[GraphEdge] = []
    degree: dict[UUID, int] = {eid: 0 for eid in node_ids}

    for row in entity_rows:
        if row.parent_id is not None and row.parent_id in node_ids:
            if len(edges) >= MAX_GRAPH_EDGES:
                truncated = True
                break
            edges.append(
                GraphEdge(
                    id=f"contains:{row.id}",
                    source=row.parent_id,
                    target=row.id,
                    relationship_type="contains",
                    label=None,
                    is_directional=True,
                )
            )
            degree[row.parent_id] += 1
            degree[row.id] += 1

    for rel in rel_rows:
        if len(edges) >= MAX_GRAPH_EDGES:
            truncated = True
            break
        edges.append(
            GraphEdge(
                id=str(rel.id),
                source=rel.source_entity_id,
                target=rel.target_entity_id,
                relationship_type=rel.relationship_type,
                label=rel.label,
                is_directional=rel.is_directional,
            )
        )
        degree[rel.source_entity_id] += 1
        degree[rel.target_entity_id] += 1

    nodes = [
        GraphNode(
            id=row.id,
            entity_type=row.entity_type,
            name=row.name,
            parent_id=row.parent_id,
            canon_status=row.canon_status,
            degree=degree[row.id],
        )
        for row in entity_rows
        if include_isolated or degree[row.id] > 0
    ]
    return GraphResponse(nodes=nodes, edges=edges, truncated=truncated)


async def get_insights(session: AsyncSession, universe_id: UUID) -> InsightsResponse:
    entities = list(
        await session.scalars(
            select(UniverseEntity).where(
                UniverseEntity.universe_id == universe_id,
                UniverseEntity.deleted_at.is_(None),
            )
        )
    )
    by_id = {e.id: e for e in entities}
    rels = list(
        await session.scalars(
            select(EntityRelationship).where(
                EntityRelationship.universe_id == universe_id,
                EntityRelationship.deleted_at.is_(None),
            )
        )
    )

    has_rel: set[UUID] = set()
    has_child: set[UUID] = set()
    places_with_history: set[UUID] = set()
    for e in entities:
        if e.parent_id is not None and e.parent_id in by_id:
            has_child.add(e.parent_id)
    for r in rels:
        has_rel.add(r.source_entity_id)
        has_rel.add(r.target_entity_id)
        if r.relationship_type in ("occurred_at", "participated_in"):
            src = by_id.get(r.source_entity_id)
            tgt = by_id.get(r.target_entity_id)
            if src and src.entity_type == EntityType.HISTORICAL_EVENT and tgt:
                places_with_history.add(tgt.id)
            if tgt and tgt.entity_type == EntityType.HISTORICAL_EVENT and src:
                places_with_history.add(src.id)

    isolated = [
        to_stub(e)
        for e in entities
        if e.id not in has_rel and e.parent_id is None and e.id not in has_child
    ]
    regions_without_history = [
        to_stub(e)
        for e in entities
        if e.entity_type
        in (EntityType.CONTINENT, EntityType.REGION, EntityType.LOCATION)
        and e.id not in places_with_history
    ]
    events_outside_period: list[EntityStub] = []
    for e in entities:
        if (
            e.entity_type == EntityType.HISTORICAL_EVENT
            and e.parent_id is not None
            and e.sort_key is not None
        ):
            period = by_id.get(e.parent_id)
            if period is not None and period.sort_key is not None:
                if e.sort_key < period.sort_key or (
                    period.end_sort_key is not None and e.sort_key > period.end_sort_key
                ):
                    events_outside_period.append(to_stub(e))

    rules_without_scope = [
        to_stub(e)
        for e in entities
        if e.entity_type == EntityType.RULE
        and not (e.attributes or {}).get("statement")
    ]

    counts = {
        "total_entities": len(entities),
        "total_relationships": len(rels),
        "isolated_entities": len(isolated),
        "regions_without_history": len(regions_without_history),
        "events_outside_period": len(events_outside_period),
        "rules_without_scope": len(rules_without_scope),
    }
    return InsightsResponse(
        isolated_entities=isolated[:50],
        regions_without_history=regions_without_history[:50],
        events_outside_period=events_outside_period[:50],
        rules_without_scope=rules_without_scope[:50],
        counts=counts,
    )
