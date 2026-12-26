"""Single write path for character profiles, their records, variants and reviews.

Functions flush; callers commit.
"""

from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.characters.schemas import (
    AbilityRead,
    ArcRead,
    CharacterCard,
    CharacterCreate,
    CharacterDossier,
    CharacterRelationRead,
    DialogueSampleRead,
    FindingRead,
    FindingResolve,
    GoalRead,
    InteractionRead,
    MemoryRead,
    PerspectiveRead,
    PerspectiveWrite,
    ProfileRead,
    ProfileUpdate,
    RelationshipEventRead,
    ReportRead,
    StateRead,
    VariantCreate,
    VariantRead,
    VisualReferenceRead,
)
from app.characters.sections import SECTION_KEYS, SECTION_MODELS, dump_section
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models.architect import EntityRelationship, UniverseAsset, UniverseEntity
from app.models.character import (
    CharacterAbility,
    CharacterArc,
    CharacterConsistencyFinding,
    CharacterConsistencyReport,
    CharacterDialogueSample,
    CharacterGoal,
    CharacterInteraction,
    CharacterMemory,
    CharacterPerspective,
    CharacterProfile,
    CharacterRelationshipEvent,
    CharacterState,
    CharacterVariant,
    CharacterVersion,
    CharacterVisualReference,
)
from app.models.enums import (
    CanonStatus,
    EntityOrigin,
    EntityType,
    FindingStatus,
    ReferenceSlot,
    TruthStatus,
    VersionOperation,
    VersionSource,
)
from app.models.universe import Universe
from app.schemas.architect import EntityCreate
from app.services.audit_service import record_event
from app.universe.entity_types import PLACE_TYPES
from app.universe.queries import to_relationship_read
from app.universe.service import (
    check_canon,
    create_entity,
    get_entity,
    to_entity_read,
)

LINK_TYPES: dict[str, frozenset[EntityType]] = {
    "event_entity_id": frozenset({EntityType.HISTORICAL_EVENT}),
    "location_entity_id": PLACE_TYPES,
    "system_entity_id": frozenset(
        {EntityType.MAGIC_SYSTEM, EntityType.TECHNOLOGY_SYSTEM}
    ),
}

type CharacterItem = (
    CharacterMemory
    | CharacterAbility
    | CharacterGoal
    | CharacterArc
    | CharacterState
    | CharacterDialogueSample
    | CharacterVisualReference
)


def read_row[T: BaseModel](schema: type[T], row: object, **extra: Any) -> T:
    values: dict[str, Any] = {}
    for name in schema.model_fields:
        if name in extra:
            values[name] = extra[name]
        elif hasattr(row, name):
            value = getattr(row, name)
            values[name] = float(value) if isinstance(value, Decimal) else value
    return schema.model_validate(values)


def audit(
    session: AsyncSession,
    universe: Universe,
    actor_user_id: UUID | None,
    action: str,
    character: UniverseEntity,
    **metadata: str,
) -> None:
    record_event(
        session,
        organization_id=universe.organization_id,
        workspace_id=universe.workspace_id,
        actor_user_id=actor_user_id,
        action=action,
        target_type="character",
        target_id=character.id,
        metadata={
            "universe_id": str(universe.id),
            "universe_name": universe.name,
            "name": character.name,
            **metadata,
        },
    )


async def get_character(
    session: AsyncSession, universe_id: UUID, character_id: UUID
) -> UniverseEntity:
    entity = await session.scalar(
        select(UniverseEntity).where(
            UniverseEntity.id == character_id,
            UniverseEntity.universe_id == universe_id,
            UniverseEntity.entity_type == EntityType.CHARACTER,
            UniverseEntity.deleted_at.is_(None),
        )
    )
    if entity is None:
        raise NotFoundError("character_not_found", "Character not found")
    return entity


async def get_profile(
    session: AsyncSession,
    character: UniverseEntity,
    *,
    lock: bool = False,
    record_initial: bool = True,
) -> CharacterProfile:
    """Characters created in the World Forge gain their profile on first use."""
    created = await session.scalar(
        insert(CharacterProfile)
        .values(
            character_id=character.id,
            universe_id=character.universe_id,
            organization_id=character.organization_id,
        )
        .on_conflict_do_nothing(index_elements=["character_id"])
        .returning(CharacterProfile.character_id)
    )
    query = select(CharacterProfile).where(
        CharacterProfile.character_id == character.id
    )
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    profile = await session.scalar(query)
    assert profile is not None
    if created is not None and record_initial:
        write_sections(
            session,
            profile,
            {},
            actor_user_id=None,
            operation=VersionOperation.CREATE,
        )
        await session.flush()
    return profile


def profile_snapshot(profile: CharacterProfile) -> dict[str, Any]:
    return {key: dict(getattr(profile, key) or {}) for key in SECTION_KEYS}


def validate_section(key: str, values: dict[str, Any]) -> dict[str, Any]:
    try:
        return dump_section(SECTION_MODELS[key].model_validate(values))
    except (KeyError, ValidationError) as exc:
        details: list[dict[str, object]] = (
            [
                {"field": ".".join(map(str, e["loc"])), "message": e["msg"]}
                for e in exc.errors()
            ]
            if isinstance(exc, ValidationError)
            else []
        )
        raise AppError(
            "invalid_profile", f"Invalid {key} section", 422, details
        ) from exc


def write_sections(
    session: AsyncSession,
    profile: CharacterProfile,
    sections: Mapping[str, dict[str, Any]],
    *,
    actor_user_id: UUID | None,
    source: VersionSource = VersionSource.MANUAL,
    operation: VersionOperation = VersionOperation.UPDATE,
) -> bool:
    changed = [
        key for key, values in sections.items() if getattr(profile, key) != values
    ]
    if not changed and operation != VersionOperation.CREATE:
        return False
    for key in changed:
        setattr(profile, key, sections[key])
    if operation != VersionOperation.CREATE:
        profile.version += 1
    session.add(
        CharacterVersion(
            organization_id=profile.organization_id,
            universe_id=profile.universe_id,
            character_id=profile.character_id,
            version=profile.version,
            operation=operation,
            source=source,
            snapshot=profile_snapshot(profile),
            changed_sections=changed,
            actor_user_id=actor_user_id,
        )
    )
    return True


async def attach_profile(
    session: AsyncSession,
    character: UniverseEntity,
    sections: Mapping[str, dict[str, Any]],
    *,
    actor_user_id: UUID | None,
    source: VersionSource = VersionSource.MANUAL,
) -> CharacterProfile:
    profile = await get_profile(session, character, lock=True, record_initial=False)
    write_sections(
        session,
        profile,
        {key: validate_section(key, sections.get(key) or {}) for key in SECTION_KEYS},
        actor_user_id=actor_user_id,
        source=source,
        operation=VersionOperation.CREATE,
    )
    await session.flush()
    return profile


async def create_character(
    session: AsyncSession,
    *,
    universe: Universe,
    payload: CharacterCreate,
    actor_user_id: UUID | None,
    can_approve: bool,
) -> UniverseEntity:
    character = await create_entity(
        session,
        universe=universe,
        payload=EntityCreate(
            entity_type=EntityType.CHARACTER,
            name=payload.name,
            summary=payload.summary,
            description=payload.description,
            canon_status=payload.canon_status,
        ),
        actor_user_id=actor_user_id,
        can_approve=can_approve,
    )
    await attach_profile(
        session,
        character,
        {key: dump_section(getattr(payload, key)) for key in SECTION_KEYS},
        actor_user_id=actor_user_id,
    )
    return character


async def update_profile(
    session: AsyncSession,
    *,
    universe: Universe,
    character: UniverseEntity,
    payload: ProfileUpdate,
    actor_user_id: UUID | None,
) -> CharacterProfile:
    profile = await get_profile(session, character, lock=True)
    check_version(profile.version, payload.expected_version)
    sections: dict[str, dict[str, Any]] = {
        key: dump_section(value)
        for key in SECTION_KEYS
        if (value := getattr(payload, key)) is not None
    }
    if write_sections(session, profile, sections, actor_user_id=actor_user_id):
        audit(
            session,
            universe,
            actor_user_id,
            "character.updated",
            character,
            sections=", ".join(sections),
        )
    await session.flush()
    return profile


async def revert_profile(
    session: AsyncSession,
    *,
    universe: Universe,
    character: UniverseEntity,
    version: int,
    actor_user_id: UUID | None,
) -> CharacterProfile:
    profile = await get_profile(session, character, lock=True)
    row = await session.scalar(
        select(CharacterVersion).where(
            CharacterVersion.character_id == character.id,
            CharacterVersion.version == version,
        )
    )
    if row is None:
        raise NotFoundError("version_not_found", "Version not found")
    write_sections(
        session,
        profile,
        {
            key: validate_section(key, row.snapshot.get(key) or {})
            for key in SECTION_KEYS
        },
        actor_user_id=actor_user_id,
        operation=VersionOperation.REVERT,
    )
    audit(session, universe, actor_user_id, "character.reverted", character)
    await session.flush()
    return profile


def check_version(current: int, expected: int) -> None:
    if current != expected:
        raise ConflictError(
            "version_conflict",
            f"Someone else changed this (now version {current}); reload and retry",
        )


async def validate_links(
    session: AsyncSession, universe_id: UUID, values: dict[str, Any]
) -> None:
    for field, allowed in LINK_TYPES.items():
        if values.get(field) is None:
            continue
        entity = await get_entity(session, universe_id, values[field])
        if entity.entity_type not in allowed:
            raise AppError(
                "invalid_link",
                f"{field} cannot point at a {entity.entity_type.value}",
                422,
            )


async def _validate_item(
    session: AsyncSession,
    model: type[Any],
    character: UniverseEntity,
    values: dict[str, Any],
    can_approve: bool,
) -> None:
    await validate_links(session, character.universe_id, values)
    if values.get("truth_status") == TruthStatus.CANON:
        check_canon(CanonStatus.CANON, can_approve)
    if "canon_status" in values:
        check_canon(values["canon_status"], can_approve)
    if model is CharacterState:
        arc = await session.scalar(
            select(CharacterArc.id).where(
                CharacterArc.id == values["arc_id"],
                CharacterArc.character_id == character.id,
                CharacterArc.deleted_at.is_(None),
            )
        )
        if arc is None:
            raise NotFoundError("arc_not_found", "Arc not found")
    if model is CharacterVisualReference:
        asset = await session.scalar(
            select(UniverseAsset).where(
                UniverseAsset.id == values["asset_id"],
                UniverseAsset.universe_id == character.universe_id,
                UniverseAsset.deleted_at.is_(None),
            )
        )
        if asset is None:
            raise NotFoundError("asset_not_found", "Asset not found")
        if not asset.content_type.startswith("image/"):
            raise AppError("invalid_reference", "A reference must be an image", 422)


async def create_item[M: CharacterItem](
    session: AsyncSession,
    model: type[M],
    *,
    universe: Universe,
    character: UniverseEntity,
    values: dict[str, Any],
    actor_user_id: UUID | None,
    can_approve: bool,
    origin: EntityOrigin = EntityOrigin.MANUAL,
) -> M:
    await _validate_item(session, model, character, values, can_approve)
    extra: dict[str, Any] = {}
    if model is CharacterState:
        extra["profile_snapshot"] = profile_snapshot(
            await get_profile(session, character)
        )
    factory: Any = model
    row: M = factory(
        organization_id=universe.organization_id,
        universe_id=universe.id,
        character_id=character.id,
        origin=origin,
        created_by_user_id=actor_user_id,
        **{**extra, **values},
    )
    session.add(row)
    audit(
        session,
        universe,
        actor_user_id,
        "character.record_added",
        character,
        record=model.__tablename__.removeprefix("character_"),
    )
    await session.flush()
    await session.refresh(row)
    return row


async def lock_item[M: CharacterItem](
    session: AsyncSession, model: type[M], character_id: UUID, item_id: UUID
) -> M:
    table: Any = model
    row: M | None = await session.scalar(
        select(table)
        .where(
            table.id == item_id,
            table.character_id == character_id,
            table.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if row is None:
        raise NotFoundError("record_not_found", "Record not found")
    return row


async def update_item[M: CharacterItem](
    session: AsyncSession,
    model: type[M],
    *,
    universe: Universe,
    character: UniverseEntity,
    item_id: UUID,
    values: dict[str, Any],
    actor_user_id: UUID | None,
    can_approve: bool,
) -> M:
    row: Any = await lock_item(session, model, character.id, item_id)
    check_version(row.version, values.pop("expected_version"))
    await _validate_item(session, model, character, values, can_approve)
    content_changed = any(getattr(row, k) != v for k, v in values.items())
    for key, value in values.items():
        setattr(row, key, value)
    if content_changed and isinstance(
        row, CharacterVisualReference | CharacterDialogueSample
    ):
        row.approved = False
    row.version += 1
    audit(
        session,
        universe,
        actor_user_id,
        "character.record_updated",
        character,
        record=model.__tablename__.removeprefix("character_"),
    )
    await session.flush()
    await session.refresh(row)
    updated: M = row
    return updated


async def delete_item(
    session: AsyncSession,
    model: type[CharacterItem],
    *,
    universe: Universe,
    character: UniverseEntity,
    item_id: UUID,
    actor_user_id: UUID | None,
) -> None:
    row = await lock_item(session, model, character.id, item_id)
    row.deleted_at = datetime.now(UTC)
    audit(
        session,
        universe,
        actor_user_id,
        "character.record_deleted",
        character,
        record=model.__tablename__.removeprefix("character_"),
    )
    await session.flush()


async def set_reference_approval(
    session: AsyncSession,
    *,
    universe: Universe,
    character: UniverseEntity,
    reference_id: UUID,
    expected_version: int,
    approved: bool,
    actor_user_id: UUID | None,
) -> CharacterVisualReference:
    # The profile lock serialises competing primaries for one character.
    await get_profile(session, character, lock=True)
    row = await lock_item(session, CharacterVisualReference, character.id, reference_id)
    check_version(row.version, expected_version)
    if approved and row.slot == ReferenceSlot.PRIMARY:
        previous = await session.scalars(
            select(CharacterVisualReference).where(
                CharacterVisualReference.character_id == character.id,
                CharacterVisualReference.slot == ReferenceSlot.PRIMARY,
                CharacterVisualReference.approved,
                CharacterVisualReference.deleted_at.is_(None),
                CharacterVisualReference.id != row.id,
            )
        )
        for other in previous:
            other.slot = ReferenceSlot.ALTERNATE
            other.version += 1
        await session.flush()
    row.approved = approved
    row.version += 1
    audit(
        session,
        universe,
        actor_user_id,
        "character.reference_approved" if approved else "character.reference_withdrawn",
        character,
    )
    await session.flush()
    await session.refresh(row)
    return row


async def set_sample_approval(
    session: AsyncSession,
    *,
    character: UniverseEntity,
    sample_id: UUID,
    expected_version: int,
    approved: bool,
) -> CharacterDialogueSample:
    row = await lock_item(session, CharacterDialogueSample, character.id, sample_id)
    check_version(row.version, expected_version)
    row.approved = approved
    row.version += 1
    await session.flush()
    await session.refresh(row)
    return row


async def get_character_relationship(
    session: AsyncSession, universe_id: UUID, relationship_id: UUID
) -> tuple[EntityRelationship, UniverseEntity, UniverseEntity]:
    relationship = await session.scalar(
        select(EntityRelationship)
        .where(
            EntityRelationship.id == relationship_id,
            EntityRelationship.universe_id == universe_id,
            EntityRelationship.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if relationship is None:
        raise NotFoundError("relationship_not_found", "Relationship not found")
    source = await get_character(session, universe_id, relationship.source_entity_id)
    target = await get_character(session, universe_id, relationship.target_entity_id)
    return relationship, source, target


async def write_perspective(
    session: AsyncSession,
    *,
    universe: Universe,
    relationship_id: UUID,
    character_id: UUID,
    payload: PerspectiveWrite,
    actor_user_id: UUID | None,
) -> CharacterPerspective:
    _, source, target = await get_character_relationship(
        session, universe.id, relationship_id
    )
    viewer = next((c for c in (source, target) if c.id == character_id), None)
    if viewer is None:
        raise NotFoundError(
            "character_not_found", "This character is not part of the relationship"
        )
    row = await session.scalar(
        select(CharacterPerspective).where(
            CharacterPerspective.relationship_id == relationship_id,
            CharacterPerspective.character_id == character_id,
        )
    )
    check_version(row.version if row else 0, payload.expected_version)
    if row is None:
        row = CharacterPerspective(
            organization_id=universe.organization_id,
            universe_id=universe.id,
            relationship_id=relationship_id,
            character_id=character_id,
            version=0,
        )
        session.add(row)
    for key, value in payload.model_dump(exclude={"expected_version"}).items():
        setattr(row, key, value)
    row.version += 1
    audit(session, universe, actor_user_id, "character.perspective_updated", viewer)
    await session.flush()
    return row


async def create_variant(
    session: AsyncSession,
    *,
    universe: Universe,
    original: UniverseEntity,
    payload: VariantCreate,
    actor_user_id: UUID | None,
    can_approve: bool,
) -> UniverseEntity:
    source_profile = await get_profile(session, original)
    variant = await create_entity(
        session,
        universe=universe,
        payload=EntityCreate(
            entity_type=EntityType.CHARACTER,
            name=payload.name,
            summary=original.summary,
            description=original.description,
        ),
        actor_user_id=actor_user_id,
        can_approve=False,
    )
    await attach_profile(
        session, variant, profile_snapshot(source_profile), actor_user_id=actor_user_id
    )
    copied: list[type[CharacterMemory | CharacterAbility | CharacterGoal]] = [
        CharacterAbility,
        CharacterGoal,
    ]
    if payload.copy_memories:
        copied.append(CharacterMemory)
    skipped = {"id", "character_id", "version", "created_at", "updated_at"}
    for model in copied:
        for row in await session.scalars(
            select(model).where(
                model.character_id == original.id, model.deleted_at.is_(None)
            )
        ):
            values = {
                column.key: getattr(row, column.key)
                for column in model.__table__.columns
                if column.key not in skipped
            }
            if not can_approve and values.get("truth_status") == TruthStatus.CANON:
                values["truth_status"] = TruthStatus.UNVERIFIED
            session.add(model(character_id=variant.id, **values))
    session.add(
        CharacterVariant(
            organization_id=universe.organization_id,
            universe_id=universe.id,
            variant_character_id=variant.id,
            original_character_id=original.id,
            kind=payload.kind,
            divergence=payload.divergence,
            original_version=source_profile.version,
        )
    )
    audit(
        session,
        universe,
        actor_user_id,
        "character.variant_created",
        variant,
        original=original.name,
    )
    await session.flush()
    return variant


async def _variants(
    session: AsyncSession, universe_id: UUID, *, character_id: UUID
) -> list[VariantRead]:
    links = list(
        await session.scalars(
            select(CharacterVariant)
            .where(
                CharacterVariant.universe_id == universe_id,
                or_(
                    CharacterVariant.original_character_id == character_id,
                    CharacterVariant.variant_character_id == character_id,
                ),
            )
            .order_by(CharacterVariant.created_at)
        )
    )
    ids = {i for x in links for i in (x.variant_character_id, x.original_character_id)}
    entities = await entities_by_id(session, universe_id, ids)
    return [
        VariantRead(
            character_id=link.variant_character_id,
            name=entities[link.variant_character_id].name,
            kind=link.kind,
            divergence=link.divergence,
            original_character_id=link.original_character_id,
            original_name=entities[link.original_character_id].name,
            original_version=link.original_version,
            created_at=link.created_at,
        )
        for link in links
        if link.variant_character_id in entities
        and link.original_character_id in entities
    ]


async def entities_by_id(
    session: AsyncSession, universe_id: UUID, ids: Iterable[UUID]
) -> dict[UUID, UniverseEntity]:
    rows = await session.scalars(
        select(UniverseEntity).where(
            UniverseEntity.universe_id == universe_id,
            UniverseEntity.id.in_(list(ids)),
            UniverseEntity.deleted_at.is_(None),
        )
    )
    return {row.id: row for row in rows}


async def list_characters(
    session: AsyncSession, universe_id: UUID
) -> list[CharacterCard]:
    rows = await session.execute(
        select(
            UniverseEntity,
            CharacterProfile,
            CharacterVariant,
            CharacterVisualReference.asset_id,
        )
        .outerjoin(CharacterProfile, CharacterProfile.character_id == UniverseEntity.id)
        .outerjoin(
            CharacterVariant,
            CharacterVariant.variant_character_id == UniverseEntity.id,
        )
        .outerjoin(
            CharacterVisualReference,
            (CharacterVisualReference.character_id == UniverseEntity.id)
            & (CharacterVisualReference.slot == ReferenceSlot.PRIMARY)
            & CharacterVisualReference.approved
            & CharacterVisualReference.deleted_at.is_(None)
            & CharacterVisualReference.asset_id.in_(
                select(UniverseAsset.id).where(UniverseAsset.deleted_at.is_(None))
            ),
        )
        .where(
            UniverseEntity.universe_id == universe_id,
            UniverseEntity.entity_type == EntityType.CHARACTER,
            UniverseEntity.deleted_at.is_(None),
        )
        .order_by(func.lower(UniverseEntity.name))
    )
    cards = []
    for entity, profile, variant, asset_id in rows:
        identity = profile.identity if profile else {}
        cards.append(
            CharacterCard(
                id=entity.id,
                name=entity.name,
                summary=entity.summary,
                canon_status=entity.canon_status,
                character_type=identity.get("custom_type")
                or identity.get("character_type"),
                nature=identity.get("nature"),
                occupation=identity.get("occupation"),
                primary_asset_id=asset_id,
                variant_of=variant.original_character_id if variant else None,
                variant_kind=variant.kind if variant else None,
                updated_at=max(
                    entity.updated_at,
                    profile.updated_at if profile else entity.updated_at,
                ),
            )
        )
    return cards


async def list_relations(
    session: AsyncSession, universe_id: UUID, character_id: UUID | None = None
) -> tuple[list[CharacterRelationRead], list[EntityRelationship]]:
    """Character-to-character relations, plus any remaining world ties."""
    query = select(EntityRelationship).where(
        EntityRelationship.universe_id == universe_id,
        EntityRelationship.deleted_at.is_(None),
    )
    if character_id is not None:
        query = query.where(
            or_(
                EntityRelationship.source_entity_id == character_id,
                EntityRelationship.target_entity_id == character_id,
            )
        )
    rows = list(await session.scalars(query.order_by(EntityRelationship.created_at)))
    entities = await entities_by_id(
        session,
        universe_id,
        {i for r in rows for i in (r.source_entity_id, r.target_entity_id)},
    )

    def is_character(entity_id: UUID) -> bool:
        entity = entities.get(entity_id)
        return entity is not None and entity.entity_type == EntityType.CHARACTER

    personal = [
        r
        for r in rows
        if is_character(r.source_entity_id) and is_character(r.target_entity_id)
    ]
    ids = [r.id for r in personal]
    perspectives = list(
        await session.scalars(
            select(CharacterPerspective).where(
                CharacterPerspective.relationship_id.in_(ids)
            )
        )
    )
    events = list(
        await session.scalars(
            select(CharacterRelationshipEvent)
            .where(
                CharacterRelationshipEvent.relationship_id.in_(ids),
                CharacterRelationshipEvent.deleted_at.is_(None),
            )
            .order_by(
                CharacterRelationshipEvent.sort_key.asc().nulls_last(),
                CharacterRelationshipEvent.created_at,
            )
        )
    )
    reads = [
        CharacterRelationRead(
            relationship=to_relationship_read(
                r, entities[r.source_entity_id], entities[r.target_entity_id]
            ),
            perspectives=[
                read_row(PerspectiveRead, p)
                for p in perspectives
                if p.relationship_id == r.id
            ],
            events=[
                read_row(RelationshipEventRead, e)
                for e in events
                if e.relationship_id == r.id
            ],
        )
        for r in personal
    ]
    return reads, [r for r in rows if r.id not in set(ids)]


async def _items[M: CharacterItem](
    session: AsyncSession, model: type[M], character_id: UUID, *order: Any
) -> list[M]:
    table: Any = model
    return list(
        await session.scalars(
            select(table)
            .where(table.character_id == character_id, table.deleted_at.is_(None))
            .order_by(*order, table.created_at)
        )
    )


async def get_dossier(
    session: AsyncSession, universe: Universe, character: UniverseEntity
) -> CharacterDossier:
    profile = await get_profile(session, character)
    relations, ties = await list_relations(session, universe.id, character.id)
    tie_entities = await entities_by_id(
        session,
        universe.id,
        {i for r in ties for i in (r.source_entity_id, r.target_entity_id)},
    )
    states = await _items(
        session, CharacterState, character.id, CharacterState.position
    )
    live_assets = set(
        await session.scalars(
            select(UniverseAsset.id).where(
                UniverseAsset.universe_id == universe.id,
                UniverseAsset.deleted_at.is_(None),
            )
        )
    )
    variants = await _variants(session, universe.id, character_id=character.id)
    return CharacterDossier(
        entity=to_entity_read(character),
        profile=read_row(ProfileRead, profile),
        ties=[
            to_relationship_read(
                r, tie_entities[r.source_entity_id], tie_entities[r.target_entity_id]
            )
            for r in ties
            if r.source_entity_id in tie_entities and r.target_entity_id in tie_entities
        ],
        relations=relations,
        memories=[
            read_row(MemoryRead, m)
            for m in await _items(
                session,
                CharacterMemory,
                character.id,
                CharacterMemory.sort_key.asc().nulls_last(),
            )
        ],
        abilities=[
            read_row(AbilityRead, a)
            for a in await _items(session, CharacterAbility, character.id)
        ],
        goals=[
            read_row(GoalRead, g)
            for g in await _items(session, CharacterGoal, character.id)
        ],
        arcs=[
            read_row(
                ArcRead,
                arc,
                states=[read_row(StateRead, s) for s in states if s.arc_id == arc.id],
            )
            for arc in await _items(session, CharacterArc, character.id)
        ],
        references=[
            read_row(VisualReferenceRead, r)
            for r in await _items(session, CharacterVisualReference, character.id)
            if r.asset_id in live_assets
        ],
        dialogue_samples=[
            read_row(DialogueSampleRead, s)
            for s in await _items(session, CharacterDialogueSample, character.id)
        ],
        variant_of=next((v for v in variants if v.character_id == character.id), None),
        variants=[v for v in variants if v.original_character_id == character.id],
    )


async def read_reports(
    session: AsyncSession, character_id: UUID, *, limit: int = 20
) -> list[ReportRead]:
    reports = list(
        await session.scalars(
            select(CharacterConsistencyReport)
            .where(CharacterConsistencyReport.character_id == character_id)
            .order_by(CharacterConsistencyReport.created_at.desc())
            .limit(limit)
        )
    )
    findings = list(
        await session.scalars(
            select(CharacterConsistencyFinding)
            .where(CharacterConsistencyFinding.report_id.in_([r.id for r in reports]))
            .order_by(CharacterConsistencyFinding.created_at)
        )
    )
    return [
        read_row(
            ReportRead,
            r,
            ai_checked=r.generation_id is not None,
            findings=[
                read_row(FindingRead, f) for f in findings if f.report_id == r.id
            ],
        )
        for r in reports
    ]


async def resolve_finding(
    session: AsyncSession,
    *,
    universe: Universe,
    character: UniverseEntity,
    finding_id: UUID,
    payload: FindingResolve,
    actor_user_id: UUID | None,
) -> CharacterConsistencyFinding:
    finding = await session.scalar(
        select(CharacterConsistencyFinding)
        .join(
            CharacterConsistencyReport,
            CharacterConsistencyReport.id == CharacterConsistencyFinding.report_id,
        )
        .where(
            CharacterConsistencyFinding.id == finding_id,
            CharacterConsistencyReport.character_id == character.id,
        )
        .with_for_update(of=CharacterConsistencyFinding)
    )
    if finding is None:
        raise NotFoundError("finding_not_found", "Finding not found")
    if payload.apply_change:
        change = finding.proposed_change
        if payload.status != FindingStatus.ACCEPTED or change is None:
            raise AppError("no_change_to_apply", "This finding has no change", 422)
        if finding.status == FindingStatus.ACCEPTED:
            raise ConflictError("finding_resolved", "This change was already accepted")
        profile = await get_profile(session, character, lock=True)
        section = dict(getattr(profile, change["section"]))
        if section.get(change["field"]) != change.get("previous"):
            raise ConflictError(
                "suggestion_stale", "The profile changed since this check was run"
            )
        section[change["field"]] = change["value"]
        write_sections(
            session,
            profile,
            {change["section"]: validate_section(change["section"], section)},
            actor_user_id=actor_user_id,
            source=VersionSource.AI_SUGGESTION,
        )
    finding.status = payload.status
    finding.resolution_note = payload.note
    finding.resolved_by_user_id = (
        None if payload.status == FindingStatus.OPEN else actor_user_id
    )
    audit(
        session,
        universe,
        actor_user_id,
        "character.finding_resolved",
        character,
        status=payload.status.value,
    )
    await session.flush()
    await session.refresh(finding)
    return finding


async def list_interactions(
    session: AsyncSession,
    universe_id: UUID,
    character_id: UUID | None = None,
    *,
    limit: int | None = 50,
) -> list[InteractionRead]:
    query = select(CharacterInteraction).where(
        CharacterInteraction.universe_id == universe_id,
        CharacterInteraction.deleted_at.is_(None),
    )
    if character_id is not None:
        query = query.where(
            CharacterInteraction.participants.contains([str(character_id)])
        )
    rows = await session.scalars(
        query.order_by(CharacterInteraction.created_at.desc()).limit(limit)
    )
    return [read_row(InteractionRead, row) for row in rows]


async def lock_interaction(
    session: AsyncSession, universe_id: UUID, interaction_id: UUID
) -> CharacterInteraction:
    row = await session.scalar(
        select(CharacterInteraction)
        .where(
            CharacterInteraction.id == interaction_id,
            CharacterInteraction.universe_id == universe_id,
            CharacterInteraction.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if row is None:
        raise NotFoundError("interaction_not_found", "Scene not found")
    return row
