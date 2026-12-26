"""Character context for AI: every line says how true it is."""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.characters.schemas import CharacterDossier
from app.characters.sections import SECTION_KEYS
from app.characters.service import get_character, get_dossier
from app.models.enums import CanonStatus, TruthStatus
from app.models.universe import Universe
from app.universe.context import UniverseContext, build_universe_context

TRUTH_LABELS = {
    TruthStatus.CANON: "FACT",
    TruthStatus.BELIEF: "BELIEF (may be untrue)",
    TruthStatus.FALSE_MEMORY: "FALSE MEMORY (character believes it, it is untrue)",
    TruthStatus.SECRET: "SECRET (true, hidden from others)",
    TruthStatus.AI_SUGGESTION: "AI SUGGESTION (not approved)",
    TruthStatus.UNVERIFIED: "UNVERIFIED",
}


@dataclass(frozen=True, slots=True)
class CharacterContext:
    universe: UniverseContext
    dossiers: list[CharacterDossier]

    @property
    def references(self) -> dict[UUID, str]:
        names = {e.id: e.name for e in self.universe.entities}
        for dossier in self.dossiers:
            names[dossier.entity.id] = dossier.entity.name
            names |= {m.id: m.title for m in dossier.memories}
        return names

    def source_metadata(self) -> dict[str, Any]:
        return {
            **self.universe.source_metadata(),
            "characters": {str(d.entity.id): d.profile.version for d in self.dossiers},
            "memory_ids": [str(m.id) for d in self.dossiers for m in d.memories],
        }

    def to_prompt(self) -> str:
        parts = [self.universe.to_prompt()]
        parts.extend(_describe(d) for d in self.dossiers)
        return "\n\n".join(parts)


def _describe(d: CharacterDossier) -> str:
    status = (
        "FACT" if d.entity.canon_status == CanonStatus.CANON else "UNAPPROVED DRAFT"
    )
    lines = [f"=== CHARACTER {d.entity.name} [{d.entity.id}] profile status: {status}"]
    if d.entity.summary:
        lines.append(d.entity.summary)
    if d.entity.description:
        lines.append(d.entity.description[:3000])
    for key in SECTION_KEYS:
        values = getattr(d.profile, key).model_dump(mode="json", exclude_none=True)
        secrets = values.pop("secrets", None)
        if values:
            lines.append(f"{key}: {json.dumps(values, ensure_ascii=False)}")
        if secrets:
            lines.append(f"SECRETS: {json.dumps(secrets, ensure_ascii=False)}")
    for m in d.memories:
        line = f"MEMORY [{m.id}] {TRUTH_LABELS[m.truth_status]}: {m.title} - {m.content[:800]}"
        if m.actual_truth:
            line += f" | what really happened: {m.actual_truth[:400]}"
        lines.append(line)
    for a in d.abilities:
        lines.append(
            f"ABILITY ({a.status.value}) {a.name}: {a.description or ''} limits: {a.limits or 'none recorded'}"
        )
    for g in d.goals:
        lines.append(f"GOAL ({g.status.value}) {g.title}: {g.motivation or ''}")
    for r in d.relations:
        rel = r.relationship
        lines.append(
            f"RELATIONSHIP {rel.source.name} / {rel.target.name}: {rel.label or rel.relationship_type}. {rel.description or ''}"
        )
        for p in r.perspectives:
            who = rel.source if rel.source.id == p.character_id else rel.target
            lines.append(
                f"  {who.name} sees it as {p.perceived_as or 'unstated'}, trust {p.trust if p.trust is not None else 'unstated'}, feels: {p.feelings or 'unstated'}, hides: {p.hidden_truth or 'nothing recorded'}"
            )
        for e in r.events:
            secret = " (SECRET)" if e.is_secret else ""
            lines.append(f"  history{secret}: {e.title} -> {e.status_after or ''}")
    for arc in d.arcs:
        label = "FACT" if arc.canon_status == CanonStatus.CANON else "UNAPPROVED DRAFT"
        lines.append(f"ARC {label} ({arc.custom_kind or arc.kind.value}): {arc.title}")
        lines.extend(
            f"  {s.position}. {s.title}: {s.description or ''}" for s in arc.states
        )
    for sample in d.dialogue_samples:
        if sample.approved:
            lines.append(f'APPROVED LINE: "{sample.line[:300]}"')
    if d.variant_of:
        lines.append(
            f"VARIANT of {d.variant_of.original_name} ({d.variant_of.kind.value}); differences from the original are intentional: {d.variant_of.divergence or ''}"
        )
    return "\n".join(lines)


async def build_character_context(
    session: AsyncSession,
    universe: Universe,
    character_ids: list[UUID],
    *,
    query: str | None = None,
    focus_ids: Iterable[UUID] = (),
) -> CharacterContext:
    dossiers = [
        await get_dossier(
            session, universe, await get_character(session, universe.id, character_id)
        )
        for character_id in character_ids
    ]
    return CharacterContext(
        universe=await build_universe_context(
            session,
            universe,
            focus_entity_ids=[*character_ids, *focus_ids],
            query=query,
            limit=40,
        ),
        dossiers=dossiers,
    )
