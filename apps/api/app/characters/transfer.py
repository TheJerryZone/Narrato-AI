"""Character records inside a universe export document."""

from collections import defaultdict
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.characters.schemas import (
    AbilityWrite,
    ArcWrite,
    DialogueSampleWrite,
    GoalWrite,
    InteractionLine,
    MemoryWrite,
    PerspectiveWrite,
    ProfileSections,
    RelationshipEventWrite,
    StateWrite,
)
from app.characters.sections import SECTION_KEYS, dump_section
from app.characters.service import (
    LINK_TYPES,
    attach_profile,
    get_dossier,
    list_interactions,
    list_relations,
    read_row,
)
from app.models.architect import UniverseEntity
from app.models.character import (
    CharacterAbility,
    CharacterArc,
    CharacterDialogueSample,
    CharacterGoal,
    CharacterInteraction,
    CharacterMemory,
    CharacterPerspective,
    CharacterRelationshipEvent,
    CharacterState,
    CharacterVariant,
)
from app.models.enums import (
    CanonStatus,
    EntityOrigin,
    EntityType,
    TruthStatus,
    VariantKind,
    VersionSource,
)
from app.models.universe import Universe
from app.schemas.common import RequestModel


class StateExport(StateWrite):
    profile_snapshot: ProfileSections = ProfileSections()


class ArcExport(ArcWrite):
    id: UUID
    states: list[StateExport] = []


class SampleExport(DialogueSampleWrite):
    approved: bool = False


class VariantExport(RequestModel):
    original_character_id: UUID
    kind: VariantKind
    divergence: str | None = Field(default=None, max_length=4000)


class CharacterExport(RequestModel):
    character_id: UUID
    profile: ProfileSections
    memories: list[MemoryWrite] = []
    abilities: list[AbilityWrite] = []
    goals: list[GoalWrite] = []
    arcs: list[ArcExport] = []
    dialogue_samples: list[SampleExport] = []
    variant: VariantExport | None = None


class PerspectiveExport(PerspectiveWrite):
    character_id: UUID


class RelationExport(RequestModel):
    relationship_id: UUID
    perspectives: list[PerspectiveExport] = []
    events: list[RelationshipEventWrite] = []


class InteractionExport(RequestModel):
    scenario: str = Field(min_length=1, max_length=4000)
    settings: dict[str, Any] = {}
    participants: list[UUID] = Field(min_length=2, max_length=6)
    transcript: list[InteractionLine]
    outcome: str | None = Field(default=None, max_length=4000)
    approved: bool = False


class CharactersExport(RequestModel):
    dossiers: list[CharacterExport] = []
    relations: list[RelationExport] = []
    interactions: list[InteractionExport] = []


async def export_characters(
    session: AsyncSession, universe: Universe
) -> dict[str, Any]:
    characters = list(
        await session.scalars(
            select(UniverseEntity)
            .where(
                UniverseEntity.universe_id == universe.id,
                UniverseEntity.entity_type == EntityType.CHARACTER,
                UniverseEntity.deleted_at.is_(None),
            )
            .order_by(UniverseEntity.created_at)
        )
    )
    live = set(
        await session.scalars(
            select(UniverseEntity.id).where(
                UniverseEntity.universe_id == universe.id,
                UniverseEntity.deleted_at.is_(None),
            )
        )
    )

    def linked[T: BaseModel](schema: type[T], row: object) -> T:
        """Links to deleted records are dropped: their targets are not exported."""
        dead = {
            field: None
            for field in LINK_TYPES
            if getattr(row, field, None) is not None and getattr(row, field) not in live
        }
        return read_row(schema, row, **dead)

    dossiers = []
    for character in characters:
        d = await get_dossier(session, universe, character)
        dossiers.append(
            CharacterExport(
                character_id=character.id,
                profile=read_row(ProfileSections, d.profile),
                memories=[linked(MemoryWrite, m) for m in d.memories],
                abilities=[linked(AbilityWrite, a) for a in d.abilities],
                goals=[read_row(GoalWrite, g) for g in d.goals],
                arcs=[
                    read_row(
                        ArcExport,
                        arc,
                        states=[linked(StateExport, state) for state in arc.states],
                    )
                    for arc in d.arcs
                ],
                dialogue_samples=[
                    read_row(SampleExport, sample) for sample in d.dialogue_samples
                ],
                variant=read_row(VariantExport, d.variant_of) if d.variant_of else None,
            )
        )
    relations, _ = await list_relations(session, universe.id)
    interactions = await list_interactions(session, universe.id, limit=None)
    return CharactersExport(
        dossiers=dossiers,
        relations=[
            RelationExport(
                relationship_id=r.relationship.id,
                perspectives=[
                    read_row(PerspectiveExport, p, expected_version=0)
                    for p in r.perspectives
                ],
                events=[read_row(RelationshipEventWrite, e) for e in r.events],
            )
            for r in relations
        ],
        interactions=[read_row(InteractionExport, scene) for scene in interactions],
    ).model_dump(mode="json")


def check_characters(
    raw: dict[str, Any],
    entity_types: dict[str, EntityType],
    relationships: dict[str, set[str]],
) -> list[tuple[str, str]]:
    try:
        doc = CharactersExport.model_validate(raw)
    except ValidationError as exc:
        return [
            ("characters." + ".".join(map(str, e["loc"])), e["msg"])
            for e in exc.errors()[:50]
        ]
    problems: list[tuple[str, str]] = []

    def need_character(path: str, character_id: UUID) -> None:
        if entity_types.get(str(character_id)) != EntityType.CHARACTER:
            problems.append((path, "Must reference a character in this document"))

    def check_links(path: str, item: Any) -> None:
        for field, allowed in LINK_TYPES.items():
            target = getattr(item, field, None)
            if target is not None and entity_types.get(str(target)) not in allowed:
                problems.append((f"{path}.{field}", "Must reference a valid entity"))

    seen: set[UUID] = set()
    for i, d in enumerate(doc.dossiers):
        path = f"characters.dossiers[{i}]"
        need_character(f"{path}.character_id", d.character_id)
        if d.character_id in seen:
            problems.append((path, "Character appears twice"))
        seen.add(d.character_id)
        for key in ("memories", "abilities"):
            for j, item in enumerate(getattr(d, key)):
                check_links(f"{path}.{key}[{j}]", item)
        for j, arc in enumerate(d.arcs):
            for k, state in enumerate(arc.states):
                check_links(f"{path}.arcs[{j}].states[{k}]", state)
        if d.variant:
            need_character(f"{path}.variant", d.variant.original_character_id)
            if d.variant.original_character_id == d.character_id:
                problems.append((f"{path}.variant", "Cannot be a variant of itself"))
    seen_relations: set[UUID] = set()
    for i, relation in enumerate(doc.relations):
        path = f"characters.relations[{i}]"
        ends = relationships.get(str(relation.relationship_id))
        if ends is None or relation.relationship_id in seen_relations:
            problems.append((path, "Must reference one relationship, once"))
            continue
        seen_relations.add(relation.relationship_id)
        viewers = [str(p.character_id) for p in relation.perspectives]
        if len(set(viewers)) != len(viewers) or not set(viewers) <= ends:
            problems.append((path, "Perspectives must belong to its two characters"))
        for viewer in relation.perspectives:
            need_character(path, viewer.character_id)
    for i, scene in enumerate(doc.interactions):
        path = f"characters.interactions[{i}]"
        for participant in scene.participants:
            # A scene outlives its cast: participants may have been deleted.
            if str(participant) in entity_types:
                need_character(path, participant)
        if any(line.speaker_id not in scene.participants for line in scene.transcript):
            problems.append((path, "Every speaker must be a participant"))
    return problems


async def import_characters(
    session: AsyncSession,
    *,
    universe: Universe,
    raw: dict[str, Any],
    entity_ids: dict[str, UUID],
    relationship_ids: dict[str, UUID],
    actor_user_id: UUID | None,
    can_approve: bool,
) -> None:
    """Restore validated records; without approval rights nothing arrives as canon."""
    doc = CharactersExport.model_validate(raw)
    scope = {"organization_id": universe.organization_id, "universe_id": universe.id}

    def values(item: RequestModel, *exclude: str) -> dict[str, Any]:
        data = item.model_dump(exclude=set(exclude))
        for field in LINK_TYPES:
            if data.get(field) is not None:
                data[field] = entity_ids[str(data[field])]
        if not can_approve:
            if data.get("truth_status") == TruthStatus.CANON:
                data["truth_status"] = TruthStatus.UNVERIFIED
            if "canon_status" in data:
                data["canon_status"] = CanonStatus.DRAFT
            if "approved" in data:
                data["approved"] = False
        return {
            **scope,
            "origin": EntityOrigin.IMPORT,
            "created_by_user_id": actor_user_id,
            **data,
        }

    for d in doc.dossiers:
        character = await session.get_one(
            UniverseEntity, entity_ids[str(d.character_id)]
        )
        own = {"character_id": character.id}
        await attach_profile(
            session,
            character,
            {key: dump_section(getattr(d.profile, key)) for key in SECTION_KEYS},
            actor_user_id=actor_user_id,
            source=VersionSource.IMPORT,
        )
        session.add_all(CharacterMemory(**own, **values(m)) for m in d.memories)
        session.add_all(CharacterAbility(**own, **values(a)) for a in d.abilities)
        session.add_all(CharacterGoal(**own, **values(g)) for g in d.goals)
        session.add_all(
            CharacterDialogueSample(**own, **values(sample))
            for sample in d.dialogue_samples
        )
        for arc in d.arcs:
            row = CharacterArc(**own, **values(arc, "id", "states"))
            session.add(row)
            await session.flush()
            for state in arc.states:
                session.add(
                    CharacterState(
                        **own,
                        **{
                            **values(state, "profile_snapshot"),
                            "arc_id": row.id,
                            "profile_snapshot": {
                                key: dump_section(getattr(state.profile_snapshot, key))
                                for key in SECTION_KEYS
                            },
                        },
                    )
                )
        if d.variant:
            session.add(
                CharacterVariant(
                    **scope,
                    variant_character_id=character.id,
                    original_character_id=entity_ids[
                        str(d.variant.original_character_id)
                    ],
                    kind=d.variant.kind,
                    divergence=d.variant.divergence,
                    original_version=1,
                )
            )
    for relation in doc.relations:
        relationship_id = relationship_ids[str(relation.relationship_id)]
        for view in relation.perspectives:
            session.add(
                CharacterPerspective(
                    **scope,
                    relationship_id=relationship_id,
                    character_id=entity_ids[str(view.character_id)],
                    **view.model_dump(exclude={"character_id", "expected_version"}),
                )
            )
        session.add_all(
            CharacterRelationshipEvent(relationship_id=relationship_id, **values(e))
            for e in relation.events
        )
    people: dict[UUID, UUID] = defaultdict(uuid4)
    people.update({UUID(old): new for old, new in entity_ids.items()})
    for scene in doc.interactions:
        settings = dict(scene.settings)
        cast = {str(p): str(people[p]) for p in scene.participants}
        location = settings.get("location_entity_id")
        if location is not None:
            mapped = entity_ids.get(str(location))
            settings["location_entity_id"] = str(mapped) if mapped else None
        if isinstance(settings.get("knowledge"), dict):
            settings["knowledge"] = {
                cast[key]: value
                for key, value in settings["knowledge"].items()
                if key in cast
            }
        session.add(
            CharacterInteraction(
                **{
                    **values(scene),
                    "settings": settings,
                    "participants": list(cast.values()),
                    "transcript": [
                        {
                            **line.model_dump(mode="json"),
                            "speaker_id": cast[str(line.speaker_id)],
                        }
                        for line in scene.transcript
                    ],
                }
            )
        )
    await session.flush()
