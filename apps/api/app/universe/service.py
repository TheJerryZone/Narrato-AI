"""Single write path for universe entities and relationships, with version history."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ConflictError, NotFoundError
from app.models.architect import EntityRelationship, UniverseEntity, UniverseVersion
from app.models.enums import (
    CanonStatus,
    EntityOrigin,
    EntityType,
    VersionOperation,
    VersionSource,
)
from app.models.universe import Universe
from app.schemas.architect import (
    EntityCreate,
    EntityRead,
    EntityStub,
    EntityUpdate,
    RelationshipCreate,
    RelationshipUpdate,
)
from app.services.audit_service import record_event
from app.universe.entity_types import ALLOWED_PARENTS, ENTITY_ATTRIBUTE_MODELS
from app.universe.relationship_types import RELATIONSHIP_TYPES

EDITABLE_ENTITY_FIELDS = (
    "name",
    "summary",
    "description",
    "parent_id",
    "attributes",
    "canon_status",
    "importance",
    "sort_key",
    "end_sort_key",
    "display_date",
)

EDITABLE_RELATIONSHIP_FIELDS = (
    "label",
    "description",
    "intensity",
    "canon_status",
    "valid_from_sort_key",
    "valid_to_sort_key",
)


def validate_attributes(
    entity_type: EntityType, attributes: dict[str, Any]
) -> dict[str, Any]:
    model = ENTITY_ATTRIBUTE_MODELS[entity_type]
    try:
        validated = model.model_validate(attributes)
    except ValidationError as exc:
        details = [
            {
                "field": ".".join(str(part) for part in error["loc"]),
                "message": error["msg"],
            }
            for error in exc.errors()
        ]
        raise AppError(
            "invalid_attributes",
            f"Invalid attributes for a {entity_type.value}",
            422,
            details,
        ) from exc
    return validated.model_dump(exclude_none=True)


def validate_chronology(entity_type: EntityType, sort_key: float | None) -> None:
    if (
        entity_type in (EntityType.HISTORICAL_EVENT, EntityType.HISTORICAL_PERIOD)
        and sort_key is None
    ):
        raise AppError(
            "sort_key_required",
            f"A {entity_type.value} needs a chronological position (sort_key)",
            422,
        )


def check_canon(canon_status: CanonStatus, can_approve: bool) -> None:
    if canon_status in (CanonStatus.CANON, CanonStatus.RETCONNED) and not can_approve:
        raise AppError(
            "canon_requires_approval",
            "Setting canon status requires the approve permission",
            403,
        )


async def get_entity(
    session: AsyncSession,
    universe_id: UUID,
    entity_id: UUID,
    *,
    include_deleted: bool = False,
    lock: bool = False,
) -> UniverseEntity:
    query = select(UniverseEntity).where(
        UniverseEntity.id == entity_id, UniverseEntity.universe_id == universe_id
    )
    if not include_deleted:
        query = query.where(UniverseEntity.deleted_at.is_(None))
    if lock:
        query = query.with_for_update()
    entity = await session.scalar(query)
    if entity is None:
        raise NotFoundError("entity_not_found", "Entity not found")
    return entity


async def _validate_parent(
    session: AsyncSession,
    universe_id: UUID,
    entity_type: EntityType,
    parent_id: UUID | None,
    moving_entity_id: UUID | None = None,
) -> UniverseEntity | None:
    if parent_id is None:
        if None not in ALLOWED_PARENTS[entity_type]:
            raise AppError(
                "invalid_parent",
                f"A {entity_type.value} requires a parent entity",
                422,
            )
        return None
    parent = await session.scalar(
        select(UniverseEntity).where(
            UniverseEntity.id == parent_id,
            UniverseEntity.universe_id == universe_id,
            UniverseEntity.deleted_at.is_(None),
        )
    )
    if parent is None:
        raise AppError("invalid_parent", "Parent entity not found", 422)
    if parent.entity_type not in ALLOWED_PARENTS[entity_type]:
        raise AppError(
            "invalid_parent",
            f"A {entity_type.value} cannot be placed under a {parent.entity_type.value}",
            422,
        )
    if moving_entity_id is not None:
        ancestor: UniverseEntity | None = parent
        while ancestor is not None:
            if ancestor.id == moving_entity_id:
                raise AppError(
                    "invalid_parent", "An entity cannot be placed under itself", 422
                )
            if ancestor.parent_id is None:
                break
            ancestor = await session.scalar(
                select(UniverseEntity).where(
                    UniverseEntity.id == ancestor.parent_id,
                    UniverseEntity.universe_id == universe_id,
                )
            )
    return parent


async def _check_duplicate_name(
    session: AsyncSession,
    universe_id: UUID,
    entity_type: EntityType,
    parent_id: UUID | None,
    name: str,
    exclude_id: UUID | None = None,
) -> None:
    query = select(UniverseEntity.id).where(
        UniverseEntity.universe_id == universe_id,
        UniverseEntity.entity_type == entity_type,
        UniverseEntity.deleted_at.is_(None),
        func.lower(UniverseEntity.name) == name.lower(),
        (UniverseEntity.parent_id.is_(None))
        if parent_id is None
        else (UniverseEntity.parent_id == parent_id),
    )
    if exclude_id is not None:
        query = query.where(UniverseEntity.id != exclude_id)
    if await session.scalar(query) is not None:
        raise ConflictError(
            "entity_name_taken", "An entity with this name already exists here"
        )


def _snapshot(entity: UniverseEntity) -> dict[str, Any]:
    return {
        field: _jsonable(getattr(entity, field)) for field in EDITABLE_ENTITY_FIELDS
    }


def _relationship_snapshot(relationship: EntityRelationship) -> dict[str, Any]:
    keys = (
        "source_entity_id",
        "target_entity_id",
        "relationship_type",
        *EDITABLE_RELATIONSHIP_FIELDS,
        "is_directional",
    )
    return {field: _jsonable(getattr(relationship, field)) for field in keys}


def _jsonable(value: object) -> object:
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def _record_version(
    session: AsyncSession,
    *,
    universe_id: UUID,
    organization_id: UUID,
    subject: UniverseEntity | EntityRelationship,
    operation: VersionOperation,
    actor_user_id: UUID | None,
    source: VersionSource,
    changed_fields: list[str],
    suggestion_id: UUID | None = None,
    operation_id: UUID | None = None,
) -> UniverseVersion:
    if isinstance(subject, UniverseEntity):
        is_entity = True
        snapshot = _snapshot(subject)
    else:
        is_entity = False
        snapshot = _relationship_snapshot(subject)
    version = UniverseVersion(
        organization_id=organization_id,
        universe_id=universe_id,
        entity_id=subject.id if is_entity else None,
        relationship_id=None if is_entity else subject.id,
        version=subject.version,
        operation=operation,
        snapshot=snapshot,
        changed_fields=changed_fields,
        actor_user_id=actor_user_id,
        source=source,
        suggestion_id=suggestion_id,
        operation_id=operation_id,
    )
    session.add(version)
    return version


def _audit_entity(
    session: AsyncSession,
    *,
    universe: object,
    action: str,
    entity: UniverseEntity,
    actor_user_id: UUID | None,
) -> None:
    record_event(
        session,
        organization_id=universe.organization_id,  # type: ignore[attr-defined]
        workspace_id=universe.workspace_id,  # type: ignore[attr-defined]
        actor_user_id=actor_user_id,
        action=action,
        target_type="entity",
        target_id=entity.id,
        metadata={
            "universe_id": str(universe.id),  # type: ignore[attr-defined]
            "universe_name": universe.name,  # type: ignore[attr-defined]
            "entity_type": entity.entity_type.value,
            "name": entity.name,
        },
    )


async def create_entity(
    session: AsyncSession,
    *,
    universe: Universe,
    payload: EntityCreate,
    actor_user_id: UUID | None,
    can_approve: bool,
    origin: EntityOrigin = EntityOrigin.MANUAL,
    source: VersionSource = VersionSource.MANUAL,
    suggestion_id: UUID | None = None,
    operation_id: UUID | None = None,
) -> UniverseEntity:
    attributes = validate_attributes(payload.entity_type, payload.attributes)
    validate_chronology(payload.entity_type, payload.sort_key)
    check_canon(payload.canon_status, can_approve)
    if (
        payload.end_sort_key is not None
        and payload.sort_key is not None
        and payload.end_sort_key < payload.sort_key
    ):
        raise AppError(
            "invalid_sort_range", "end_sort_key must be at or after sort_key", 422
        )
    await _validate_parent(session, universe.id, payload.entity_type, payload.parent_id)
    await _check_duplicate_name(
        session, universe.id, payload.entity_type, payload.parent_id, payload.name
    )
    entity = UniverseEntity(
        organization_id=universe.organization_id,
        universe_id=universe.id,
        entity_type=payload.entity_type,
        name=payload.name,
        summary=payload.summary,
        description=payload.description,
        parent_id=payload.parent_id,
        attributes=attributes,
        canon_status=payload.canon_status,
        importance=payload.importance,
        sort_key=payload.sort_key,
        end_sort_key=payload.end_sort_key,
        display_date=payload.display_date,
        origin=origin,
        version=1,
        created_by_user_id=actor_user_id,
        updated_by_user_id=actor_user_id,
    )
    session.add(entity)
    await session.flush()
    _record_version(
        session,
        universe_id=universe.id,
        organization_id=universe.organization_id,
        subject=entity,
        operation=VersionOperation.CREATE,
        actor_user_id=actor_user_id,
        source=source,
        changed_fields=list(EDITABLE_ENTITY_FIELDS),
        suggestion_id=suggestion_id,
        operation_id=operation_id,
    )
    _audit_entity(
        session,
        universe=universe,
        action="entity.created",
        entity=entity,
        actor_user_id=actor_user_id,
    )
    return entity


async def update_entity(
    session: AsyncSession,
    *,
    universe: Universe,
    entity_id: UUID,
    payload: EntityUpdate,
    actor_user_id: UUID | None,
    can_approve: bool,
    source: VersionSource = VersionSource.MANUAL,
    suggestion_id: UUID | None = None,
) -> UniverseEntity:
    entity = await get_entity(session, universe.id, entity_id, lock=True)
    if entity.version != payload.expected_version:
        raise ConflictError(
            "version_conflict",
            f"This entity is at version {entity.version}; reload and retry",
        )
    target_canon = (
        payload.canon_status
        if payload.canon_status is not None
        else entity.canon_status
    )
    check_canon(target_canon, can_approve)
    if payload.move:
        await _validate_parent(
            session,
            universe.id,
            entity.entity_type,
            payload.parent_id,
            moving_entity_id=entity.id,
        )
    if payload.name is not None and payload.name.lower() != entity.name.lower():
        await _check_duplicate_name(
            session,
            universe.id,
            entity.entity_type,
            payload.parent_id if payload.move else entity.parent_id,
            payload.name,
            exclude_id=entity.id,
        )
    changes: dict[str, object] = {}
    for field in EDITABLE_ENTITY_FIELDS:
        if field == "parent_id":
            if payload.move:
                changes["parent_id"] = payload.parent_id
            continue
        if field == "attributes" and payload.attributes is not None:
            merged = dict(entity.attributes)
            merged.update(payload.attributes)
            changes["attributes"] = validate_attributes(entity.entity_type, merged)
            continue
        value = getattr(payload, field, None)
        if value is not None:
            changes[field] = value
    raw_sort = changes.get("sort_key", entity.sort_key)
    raw_end = changes.get("end_sort_key", entity.end_sort_key)
    sort_key = float(raw_sort) if isinstance(raw_sort, int | float | Decimal) else None
    end_sort_key = (
        float(raw_end) if isinstance(raw_end, int | float | Decimal) else None
    )
    validate_chronology(entity.entity_type, sort_key)
    if sort_key is not None and end_sort_key is not None and end_sort_key < sort_key:
        raise AppError(
            "invalid_sort_range", "end_sort_key must be at or after sort_key", 422
        )
    changed_fields: list[str] = []
    for field, value in changes.items():
        if _jsonable(getattr(entity, field)) != _jsonable(value):
            setattr(entity, field, value)
            changed_fields.append(field)
    if changed_fields:
        entity.version += 1
        entity.updated_by_user_id = actor_user_id
        _record_version(
            session,
            universe_id=universe.id,
            organization_id=universe.organization_id,
            subject=entity,
            operation=VersionOperation.UPDATE,
            actor_user_id=actor_user_id,
            source=source,
            changed_fields=changed_fields,
            suggestion_id=suggestion_id,
        )
        _audit_entity(
            session,
            universe=universe,
            action="entity.updated",
            entity=entity,
            actor_user_id=actor_user_id,
        )
    return entity


async def delete_entity(
    session: AsyncSession,
    *,
    universe: Universe,
    entity_id: UUID,
    cascade: bool,
    actor_user_id: UUID | None,
) -> None:
    entity = await get_entity(session, universe.id, entity_id, lock=True)
    children = await session.scalars(
        select(UniverseEntity.id).where(
            UniverseEntity.universe_id == universe.id,
            UniverseEntity.parent_id == entity.id,
            UniverseEntity.deleted_at.is_(None),
        )
    )
    child_ids = list(children)
    if child_ids and not cascade:
        raise ConflictError(
            "entity_has_children",
            "This entity has entries beneath it; delete them first or use cascade",
        )
    operation_id = uuid4()
    now = datetime.now(UTC)
    targets = [entity]
    if child_ids:
        descendants = await session.scalars(
            select(UniverseEntity).where(
                UniverseEntity.universe_id == universe.id,
                UniverseEntity.deleted_at.is_(None),
            )
        )
        by_parent: dict[UUID | None, list[UniverseEntity]] = {}
        for candidate in descendants:
            by_parent.setdefault(candidate.parent_id, []).append(candidate)
        queue = list(by_parent.get(entity.id, []))
        while queue:
            child = queue.pop()
            targets.append(child)
            queue.extend(by_parent.get(child.id, []))
    target_ids = [target.id for target in targets]
    await session.execute(
        select(EntityRelationship)
        .where(
            EntityRelationship.universe_id == universe.id,
            EntityRelationship.deleted_at.is_(None),
            or_(
                EntityRelationship.source_entity_id.in_(target_ids),
                EntityRelationship.target_entity_id.in_(target_ids),
            ),
        )
        .with_for_update()
    )
    relationships = await session.scalars(
        select(EntityRelationship).where(
            EntityRelationship.universe_id == universe.id,
            EntityRelationship.deleted_at.is_(None),
            or_(
                EntityRelationship.source_entity_id.in_(target_ids),
                EntityRelationship.target_entity_id.in_(target_ids),
            ),
        )
    )
    for relationship in relationships:
        relationship.deleted_at = now
        relationship.deleted_by_user_id = actor_user_id
        relationship.deleted_by_operation_id = operation_id
        relationship.version += 1
        _record_version(
            session,
            universe_id=universe.id,
            organization_id=universe.organization_id,
            subject=relationship,
            operation=VersionOperation.DELETE,
            actor_user_id=actor_user_id,
            source=VersionSource.MANUAL,
            changed_fields=["deleted"],
            operation_id=operation_id,
        )
    from sqlalchemy import delete as sql_delete

    from app.models.architect import AtlasFeature

    await session.execute(
        sql_delete(AtlasFeature).where(
            AtlasFeature.universe_id == universe.id,
            AtlasFeature.entity_id.in_(target_ids),
        )
    )
    for target in targets:
        target.deleted_at = now
        target.deleted_by_user_id = actor_user_id
        target.deleted_by_operation_id = operation_id
        target.version += 1
        _record_version(
            session,
            universe_id=universe.id,
            organization_id=universe.organization_id,
            subject=target,
            operation=VersionOperation.DELETE,
            actor_user_id=actor_user_id,
            source=VersionSource.MANUAL,
            changed_fields=["deleted"],
            operation_id=operation_id,
        )
    _audit_entity(
        session,
        universe=universe,
        action="entity.deleted",
        entity=entity,
        actor_user_id=actor_user_id,
    )


async def restore_entity(
    session: AsyncSession,
    *,
    universe: Universe,
    entity_id: UUID,
    actor_user_id: UUID | None,
) -> UniverseEntity:
    entity = await get_entity(
        session, universe.id, entity_id, include_deleted=True, lock=True
    )
    if entity.deleted_at is None:
        raise ConflictError("entity_not_deleted", "This entity is not deleted")
    if entity.parent_id is not None:
        parent = await session.scalar(
            select(UniverseEntity).where(
                UniverseEntity.id == entity.parent_id,
                UniverseEntity.universe_id == universe.id,
            )
        )
        if parent is None or parent.deleted_at is not None:
            raise ConflictError("parent_deleted", "Restore the parent entity first")
    await _check_duplicate_name(
        session,
        universe.id,
        entity.entity_type,
        entity.parent_id,
        entity.name,
        exclude_id=entity.id,
    )
    operation_id = entity.deleted_by_operation_id
    entity.deleted_at = None
    entity.deleted_by_user_id = None
    entity.deleted_by_operation_id = None
    entity.version += 1
    entity.updated_by_user_id = actor_user_id
    _record_version(
        session,
        universe_id=universe.id,
        organization_id=universe.organization_id,
        subject=entity,
        operation=VersionOperation.RESTORE,
        actor_user_id=actor_user_id,
        source=VersionSource.MANUAL,
        changed_fields=["deleted"],
    )
    if operation_id is not None:
        related = await session.scalars(
            select(EntityRelationship)
            .where(
                EntityRelationship.universe_id == universe.id,
                EntityRelationship.deleted_by_operation_id == operation_id,
            )
            .with_for_update()
        )
        for relationship in related:
            other_id = (
                relationship.target_entity_id
                if relationship.source_entity_id == entity.id
                else relationship.source_entity_id
            )
            other = await session.scalar(
                select(UniverseEntity.deleted_at).where(UniverseEntity.id == other_id)
            )
            if other is not None:
                continue
            relationship.deleted_at = None
            relationship.deleted_by_user_id = None
            relationship.deleted_by_operation_id = None
            relationship.version += 1
            _record_version(
                session,
                universe_id=universe.id,
                organization_id=universe.organization_id,
                subject=relationship,
                operation=VersionOperation.RESTORE,
                actor_user_id=actor_user_id,
                source=VersionSource.MANUAL,
                changed_fields=["deleted"],
            )
        descendants = await session.scalars(
            select(UniverseEntity)
            .where(
                UniverseEntity.universe_id == universe.id,
                UniverseEntity.deleted_by_operation_id == operation_id,
            )
            .with_for_update()
        )
        for descendant in descendants:
            if descendant.id == entity.id:
                continue
            descendant.deleted_at = None
            descendant.deleted_by_user_id = None
            descendant.deleted_by_operation_id = None
            descendant.version += 1
            _record_version(
                session,
                universe_id=universe.id,
                organization_id=universe.organization_id,
                subject=descendant,
                operation=VersionOperation.RESTORE,
                actor_user_id=actor_user_id,
                source=VersionSource.MANUAL,
                changed_fields=["deleted"],
            )
    _audit_entity(
        session,
        universe=universe,
        action="entity.restored",
        entity=entity,
        actor_user_id=actor_user_id,
    )
    return entity


async def revert_entity(
    session: AsyncSession,
    *,
    universe: Universe,
    entity_id: UUID,
    target_version: int,
    actor_user_id: UUID | None,
    can_approve: bool,
) -> UniverseEntity:
    entity = await get_entity(session, universe.id, entity_id, lock=True)
    row = await session.scalar(
        select(UniverseVersion).where(
            UniverseVersion.entity_id == entity.id,
            UniverseVersion.version == target_version,
        )
    )
    if row is None:
        raise NotFoundError("version_not_found", "Version not found")
    snapshot: dict[str, Any] = row.snapshot
    check_canon(CanonStatus(snapshot.get("canon_status", "draft")), can_approve)
    if entity.parent_id != snapshot.get("parent_id") or entity.parent_id is not None:
        parent_id = UUID(snapshot["parent_id"]) if snapshot.get("parent_id") else None
        await _validate_parent(
            session,
            universe.id,
            entity.entity_type,
            parent_id,
            moving_entity_id=entity.id,
        )
    changed_fields: list[str] = []
    for field in EDITABLE_ENTITY_FIELDS:
        value = snapshot.get(field)
        if field == "parent_id":
            value = UUID(value) if value else None
        if field == "attributes" and value is not None:
            value = validate_attributes(entity.entity_type, value)
        if _jsonable(getattr(entity, field)) != _jsonable(value):
            setattr(entity, field, value)
            changed_fields.append(field)
    if changed_fields:
        entity.version += 1
        entity.updated_by_user_id = actor_user_id
        _record_version(
            session,
            universe_id=universe.id,
            organization_id=universe.organization_id,
            subject=entity,
            operation=VersionOperation.REVERT,
            actor_user_id=actor_user_id,
            source=VersionSource.MANUAL,
            changed_fields=changed_fields,
        )
        _audit_entity(
            session,
            universe=universe,
            action="entity.reverted",
            entity=entity,
            actor_user_id=actor_user_id,
        )
    return entity


def validate_relationship_payload(payload: RelationshipCreate) -> None:
    spec = RELATIONSHIP_TYPES.get(payload.relationship_type)
    if spec is None:
        raise AppError(
            "unknown_relationship_type",
            f"Unknown relationship type: {payload.relationship_type}",
            422,
        )
    if spec.requires_label and not payload.label:
        raise AppError("label_required", "A custom relationship needs a label", 422)


def _validate_endpoints(
    source: UniverseEntity, target: UniverseEntity, relationship_type: str
) -> tuple[bool, UniverseEntity, UniverseEntity]:
    spec = RELATIONSHIP_TYPES[relationship_type]
    directional = spec.directional
    source_ok = spec.source_types is None or source.entity_type in spec.source_types
    target_ok = spec.target_types is None or target.entity_type in spec.target_types
    if directional:
        if not (source_ok and target_ok):
            raise AppError(
                "invalid_relationship_endpoints",
                f"A {relationship_type} relationship cannot join these entity types",
                422,
            )
    else:
        flipped_source_ok = (
            spec.source_types is None or target.entity_type in spec.source_types
        )
        flipped_target_ok = (
            spec.target_types is None or source.entity_type in spec.target_types
        )
        if not ((source_ok and target_ok) or (flipped_source_ok and flipped_target_ok)):
            raise AppError(
                "invalid_relationship_endpoints",
                f"A {relationship_type} relationship cannot join these entity types",
                422,
            )
        if source.id > target.id:
            source, target = target, source
    return directional, source, target


async def create_relationship(
    session: AsyncSession,
    *,
    universe: Universe,
    payload: RelationshipCreate,
    actor_user_id: UUID | None,
    can_approve: bool,
    origin: EntityOrigin = EntityOrigin.MANUAL,
    source: VersionSource = VersionSource.MANUAL,
    suggestion_id: UUID | None = None,
) -> EntityRelationship:
    validate_relationship_payload(payload)
    if payload.source_entity_id == payload.target_entity_id:
        raise AppError("invalid_relationship", "An entity cannot relate to itself", 422)
    check_canon(payload.canon_status, can_approve)
    source_entity = await get_entity(session, universe.id, payload.source_entity_id)
    target_entity = await get_entity(session, universe.id, payload.target_entity_id)
    directional, normalized_source, normalized_target = _validate_endpoints(
        source_entity, target_entity, payload.relationship_type
    )
    duplicate = await session.scalar(
        select(EntityRelationship.id).where(
            EntityRelationship.universe_id == universe.id,
            EntityRelationship.deleted_at.is_(None),
            EntityRelationship.source_entity_id == normalized_source.id,
            EntityRelationship.target_entity_id == normalized_target.id,
            EntityRelationship.relationship_type == payload.relationship_type,
            func.lower(func.coalesce(EntityRelationship.label, ""))
            == (payload.label or "").lower(),
        )
    )
    if duplicate is not None:
        raise ConflictError("relationship_exists", "This relationship already exists")
    relationship = EntityRelationship(
        organization_id=universe.organization_id,
        universe_id=universe.id,
        source_entity_id=normalized_source.id,
        target_entity_id=normalized_target.id,
        relationship_type=payload.relationship_type,
        label=payload.label,
        description=payload.description,
        is_directional=directional,
        intensity=payload.intensity,
        canon_status=payload.canon_status,
        valid_from_sort_key=payload.valid_from_sort_key,
        valid_to_sort_key=payload.valid_to_sort_key,
        origin=origin,
        version=1,
        created_by_user_id=actor_user_id,
        updated_by_user_id=actor_user_id,
    )
    session.add(relationship)
    await session.flush()
    _record_version(
        session,
        universe_id=universe.id,
        organization_id=universe.organization_id,
        subject=relationship,
        operation=VersionOperation.CREATE,
        actor_user_id=actor_user_id,
        source=source,
        changed_fields=list(EDITABLE_RELATIONSHIP_FIELDS) + ["endpoints"],
        suggestion_id=suggestion_id,
    )
    record_event(
        session,
        organization_id=universe.organization_id,
        workspace_id=universe.workspace_id,
        actor_user_id=actor_user_id,
        action="relationship.created",
        target_type="relationship",
        target_id=relationship.id,
        metadata={
            "universe_id": str(universe.id),
            "universe_name": universe.name,
            "relationship_type": relationship.relationship_type,
            "name": payload.label or relationship.relationship_type,
        },
    )
    return relationship


async def update_relationship(
    session: AsyncSession,
    *,
    universe: Universe,
    relationship_id: UUID,
    payload: RelationshipUpdate,
    actor_user_id: UUID | None,
    can_approve: bool,
) -> EntityRelationship:
    relationship = await session.scalar(
        select(EntityRelationship)
        .where(
            EntityRelationship.id == relationship_id,
            EntityRelationship.universe_id == universe.id,
            EntityRelationship.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if relationship is None:
        raise NotFoundError("relationship_not_found", "Relationship not found")
    if relationship.version != payload.expected_version:
        raise ConflictError(
            "version_conflict",
            f"This relationship is at version {relationship.version}; reload and retry",
        )
    target_canon = (
        payload.canon_status
        if payload.canon_status is not None
        else relationship.canon_status
    )
    check_canon(target_canon, can_approve)
    spec = RELATIONSHIP_TYPES[relationship.relationship_type]
    if spec.requires_label and payload.label is not None and not payload.label:
        raise AppError("label_required", "A custom relationship needs a label", 422)
    changed_fields: list[str] = []
    for field in EDITABLE_RELATIONSHIP_FIELDS:
        value = getattr(payload, field, None)
        if value is not None and _jsonable(getattr(relationship, field)) != _jsonable(
            value
        ):
            setattr(relationship, field, value)
            changed_fields.append(field)
    if changed_fields:
        relationship.version += 1
        relationship.updated_by_user_id = actor_user_id
        _record_version(
            session,
            universe_id=universe.id,
            organization_id=universe.organization_id,
            subject=relationship,
            operation=VersionOperation.UPDATE,
            actor_user_id=actor_user_id,
            source=VersionSource.MANUAL,
            changed_fields=changed_fields,
        )
    return relationship


async def delete_relationship(
    session: AsyncSession,
    *,
    universe: Universe,
    relationship_id: UUID,
    actor_user_id: UUID | None,
) -> None:
    relationship = await session.scalar(
        select(EntityRelationship)
        .where(
            EntityRelationship.id == relationship_id,
            EntityRelationship.universe_id == universe.id,
            EntityRelationship.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if relationship is None:
        raise NotFoundError("relationship_not_found", "Relationship not found")
    relationship.deleted_at = datetime.now(UTC)
    relationship.deleted_by_user_id = actor_user_id
    relationship.version += 1
    _record_version(
        session,
        universe_id=universe.id,
        organization_id=universe.organization_id,
        subject=relationship,
        operation=VersionOperation.DELETE,
        actor_user_id=actor_user_id,
        source=VersionSource.MANUAL,
        changed_fields=["deleted"],
    )


async def read_versions(
    session: AsyncSession,
    universe_id: UUID,
    *,
    entity_id: UUID | None = None,
    relationship_id: UUID | None = None,
) -> list[UniverseVersion]:
    query = select(UniverseVersion).where(UniverseVersion.universe_id == universe_id)
    if entity_id is not None:
        query = query.where(UniverseVersion.entity_id == entity_id)
    if relationship_id is not None:
        query = query.where(UniverseVersion.relationship_id == relationship_id)
    rows = await session.scalars(query.order_by(UniverseVersion.version.desc()))
    return list(rows)


def to_entity_read(entity: UniverseEntity) -> EntityRead:
    return EntityRead(
        id=entity.id,
        universe_id=entity.universe_id,
        entity_type=entity.entity_type,
        name=entity.name,
        summary=entity.summary,
        description=entity.description,
        parent_id=entity.parent_id,
        attributes=entity.attributes or {},
        canon_status=entity.canon_status,
        importance=entity.importance,
        sort_key=float(entity.sort_key) if entity.sort_key is not None else None,
        end_sort_key=float(entity.end_sort_key)
        if entity.end_sort_key is not None
        else None,
        display_date=entity.display_date,
        origin=entity.origin,
        version=entity.version,
        created_at=entity.created_at,
        updated_at=entity.updated_at,
        deleted_at=entity.deleted_at,
    )


def to_stub(entity: UniverseEntity) -> EntityStub:
    return EntityStub(id=entity.id, entity_type=entity.entity_type, name=entity.name)
