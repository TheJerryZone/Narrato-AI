"""Structured retrieval interface for Universe Architect AI and future story systems."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.architect import EntityRelationship, UniverseEntity, UniverseSettings
from app.models.enums import EntityType
from app.models.universe import Universe
from app.universe.entity_types import RULE_TYPES


@dataclass(frozen=True, slots=True)
class ContextEntity:
    id: UUID
    entity_type: EntityType
    name: str
    summary: str | None
    attributes: dict[str, Any]
    canon_status: str
    parent_id: UUID | None
    version: int


@dataclass(frozen=True, slots=True)
class ContextRelationship:
    id: UUID
    source_id: UUID
    target_id: UUID
    relationship_type: str
    label: str | None


@dataclass(frozen=True, slots=True)
class UniverseContext:
    universe_id: UUID
    universe_name: str
    tagline: str | None
    genre: str
    description: str | None
    settings_version: int
    settings_summary: dict[str, Any]
    entities: list[ContextEntity]
    relationships: list[ContextRelationship]

    @property
    def entity_map(self) -> dict[UUID, ContextEntity]:
        return {e.id: e for e in self.entities}

    def source_metadata(self) -> dict[str, Any]:
        return {
            "settings_version": self.settings_version,
            "entity_ids": [str(e.id) for e in self.entities],
            "versions": {str(e.id): e.version for e in self.entities},
        }

    def to_prompt(self) -> str:
        lines = [
            f"UNIVERSE: {self.universe_name} ({self.genre})",
        ]
        if self.tagline:
            lines.append(f"Tagline: {self.tagline}")
        if self.description:
            lines.append(f"Description: {self.description[:800]}")
        for key, value in self.settings_summary.items():
            if value:
                lines.append(f"{key}: {str(value)[:500]}")
        lines.append("")
        lines.append("ENTITIES (reference using [E:<id>]):")
        if not self.entities:
            lines.append("(none yet)")
        for e in self.entities:
            attrs = ", ".join(
                f"{k}={str(v)[:140]}" for k, v in list(e.attributes.items())[:6] if v
            )
            parts = [f"[E:{e.id}] ({e.entity_type.value}, {e.canon_status}) {e.name}"]
            if e.summary:
                parts.append(f"— {e.summary[:240]}")
            if attrs:
                parts.append(f"[{attrs}]")
            lines.append(" ".join(parts))
        if self.relationships:
            lines.append("")
            lines.append("RELATIONSHIPS:")
            by_id = self.entity_map
            for r in self.relationships:
                src = by_id.get(r.source_id)
                tgt = by_id.get(r.target_id)
                if src and tgt:
                    label = f" ({r.label})" if r.label else ""
                    lines.append(
                        f"- {src.name} [E:{src.id}] --{r.relationship_type}{label}--> {tgt.name} [E:{tgt.id}]"
                    )
        return "\n".join(lines)


async def build_universe_context(
    session: AsyncSession,
    universe: Universe,
    *,
    focus_entity_ids: list[UUID] | None = None,
    query: str | None = None,
    entity_types: list[EntityType] | None = None,
    limit: int = 80,
) -> UniverseContext:
    settings = await session.get(UniverseSettings, universe.id)
    settings_summary = (
        {
            "core_concept": settings.core_concept,
            "narrative_tone": settings.narrative_tone,
            "world_configuration": (
                settings.world_configuration.value
                if settings.world_configuration
                else None
            ),
            "differentiator": settings.differentiator,
            "central_conflict": settings.central_conflict,
            "world_uniqueness": settings.world_uniqueness,
            "defining_rules": settings.defining_rules,
            "calendar": f"{settings.calendar_name} ({settings.time_unit_label})",
        }
        if settings
        else {}
    )

    all_entities = list(
        await session.scalars(
            select(UniverseEntity).where(
                UniverseEntity.universe_id == universe.id,
                UniverseEntity.deleted_at.is_(None),
            )
        )
    )
    by_id = {e.id: e for e in all_entities}
    all_rels = list(
        await session.scalars(
            select(EntityRelationship).where(
                EntityRelationship.universe_id == universe.id,
                EntityRelationship.deleted_at.is_(None),
            )
        )
    )

    selected: list[UniverseEntity] = []
    seen: set[UUID] = set()

    def _add(entity: UniverseEntity) -> None:
        if entity.id not in seen and len(selected) < limit:
            seen.add(entity.id)
            selected.append(entity)

    # 1. Always include rules, magic systems, technology systems (up to 30)
    rule_count = 0
    for e in all_entities:
        if e.entity_type in RULE_TYPES and rule_count < 30:
            _add(e)
            rule_count += 1

    # 2. Focus entities and 1-hop neighbors
    focus_set = set(focus_entity_ids or [])
    for fid in focus_set:
        if fid in by_id:
            _add(by_id[fid])
    if focus_set:
        for rel in all_rels:
            if rel.source_entity_id in focus_set and rel.target_entity_id in by_id:
                _add(by_id[rel.target_entity_id])
            elif rel.target_entity_id in focus_set and rel.source_entity_id in by_id:
                _add(by_id[rel.source_entity_id])

    # 3. Query matches
    if query and query.strip():
        tokens = [t.lower() for t in query.split() if len(t) >= 3]
        for e in all_entities:
            haystack = f"{e.name} {e.summary or ''}".lower()
            if any(tok in haystack for tok in tokens):
                _add(e)

    # 4. Requested entity types
    if entity_types:
        type_set = set(entity_types)
        for e in all_entities:
            if e.entity_type in type_set:
                _add(e)

    # 5. Most connected remaining entities
    degree: dict[UUID, int] = {e.id: 0 for e in all_entities}
    for rel in all_rels:
        if rel.source_entity_id in degree:
            degree[rel.source_entity_id] += 1
        if rel.target_entity_id in degree:
            degree[rel.target_entity_id] += 1
    for e in sorted(all_entities, key=lambda x: (-degree[x.id], x.name)):
        _add(e)

    included_ids = {e.id for e in selected}
    rels = [
        ContextRelationship(
            id=r.id,
            source_id=r.source_entity_id,
            target_id=r.target_entity_id,
            relationship_type=r.relationship_type,
            label=r.label,
        )
        for r in all_rels
        if r.source_entity_id in included_ids and r.target_entity_id in included_ids
    ]

    return UniverseContext(
        universe_id=universe.id,
        universe_name=universe.name,
        tagline=universe.tagline,
        genre=universe.custom_genre or universe.genre.value,
        description=universe.description,
        settings_version=settings.version if settings else 1,
        settings_summary=settings_summary,
        entities=[
            ContextEntity(
                id=e.id,
                entity_type=e.entity_type,
                name=e.name,
                summary=e.summary,
                attributes=e.attributes or {},
                canon_status=e.canon_status.value,
                parent_id=e.parent_id,
                version=e.version,
            )
            for e in selected
        ],
        relationships=rels,
    )
