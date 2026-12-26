"""Budgeted, labelled excerpts. Only returned source IDs can be cited."""

import json
import re
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select

from app.characters.context import TRUTH_LABELS, build_character_context
from app.models import EntityRelationship, StoryApproval, StoryVersion, UniverseEntity
from app.stories.schemas import Section, WritingRequest
from app.stories.service import Desk


@dataclass
class Context:
    text: str
    sources: dict[str, dict[str, str]]


async def retrieve(
    d: Desk, v: StoryVersion, items: list[Section], focus: Section, req: WritingRequest
) -> Context:
    settings = items[0].settings
    assert settings
    budget = settings.context_tokens * 3
    terms = set(re.findall(r"\w{3,}", req.direction.lower()))
    pos = items.index(focus)
    approved = set(
        await d.db.scalars(
            select(StoryApproval.item_id).where(StoryApproval.version_id == v.id)
        )
    )

    def score(row: tuple[int, Section]) -> float:
        j, i = row
        match = sum(
            term in (i.title + " " + i.description + " " + i.body[:2000]).lower()
            for term in sorted(terms)[:20]
        )
        return (
            20
            * (
                i.id in focus.links
                or i.id == focus.parent_id
                or i.parent_id == focus.id
            )
            + 12 * (j == pos - 1)
            + 8 * (i.kind in ("beat", "plot", "ending"))
            + 5 * bool(set(focus.characters) & set(i.characters))
            + match * 5
            + 1 / (1 + abs(j - pos))
        )

    ranked = [
        x
        for _, x in sorted(enumerate(items), key=score, reverse=True)
        if x not in (focus, items[0])
    ]
    featured = [focus, items[0], *ranked[:4]]
    cast = list(dict.fromkeys(k for i in featured for k in i.characters))
    places = list(dict.fromkeys(k for i in featured for k in [*i.events, *i.locations]))
    if settings.relationship_id:
        rel = await d.db.scalar(
            select(EntityRelationship).where(
                EntityRelationship.id == settings.relationship_id,
                EntityRelationship.universe_id == d.universe.id,
                EntityRelationship.deleted_at.is_(None),
            )
        )
        if rel:
            cast.extend([rel.source_entity_id, rel.target_entity_id])
            places.extend([rel.source_entity_id, rel.target_entity_id])
    live = set(
        await d.db.scalars(
            select(UniverseEntity.id).where(
                UniverseEntity.id.in_(cast),
                UniverseEntity.universe_id == d.universe.id,
                UniverseEntity.entity_type == "character",
                UniverseEntity.deleted_at.is_(None),
            )
        )
    )
    people = await build_character_context(
        d.db,
        d.universe,
        [i for i in dict.fromkeys(cast) if i in live][:8],
        query=req.direction[:400],
        focus_ids=places[:20],
    )
    sources = {}
    parts = []

    def add(key: UUID, label: str, text: str, limit: int) -> None:
        nonlocal budget
        prefix = f"[{key}] {label[:280]}: "
        remaining = min(budget, limit) - len(prefix) - 1
        if remaining < 40:
            return
        excerpt = text[:remaining]
        parts.append(prefix + excerpt)
        sources[str(key)] = {"id": str(key), "title": label, "excerpt": excerpt[:400]}
        budget -= len(parts[-1]) + 1

    def section(i: Section, limit: int) -> None:
        state = "approved" if None in approved or i.id in approved else "draft"
        meta = i.model_dump_json(
            exclude_defaults=True, exclude={"body", "title", "id", "kind"}
        )
        body = i.body
        if len(body) > limit // 2:
            body = body[: limit // 5] + " […] " + body[-limit // 4 :]
        add(i.id, f"{i.kind} · {state} · {i.title}", body + " " + meta, limit)

    section(focus, budget // 4)
    if items[0] != focus:
        section(items[0], budget // 7)
    allowance = budget // 3 // max(1, len(people.dossiers))
    for p in people.dossiers:
        voice = json.dumps(
            p.profile.voice.model_dump(exclude_none=True), ensure_ascii=False
        )
        personality = p.profile.personality.model_dump_json(exclude_none=True)
        lines = [s.line[:160] for s in p.dialogue_samples if s.approved][:3]
        relations = [
            f"{r.relationship.source.name}/{r.relationship.target.name}: {r.relationship.relationship_type} {r.relationship.description or ''} "
            + ", ".join(
                f"{q.character_id} feels {q.feelings}, sees {q.perceived_as}"
                for q in r.perspectives
            )
            for r in p.relations[:5]
        ]
        add(
            p.entity.id,
            f"{p.entity.name} · {p.entity.canon_status}",
            f"Voice {voice[: allowance // 4]}, examples {lines}, personality {personality[: allowance // 5]}, relationships {relations}, goals {[g.title for g in p.goals]}",
            allowance * 2 // 3,
        )
        for m in p.memories[:2]:
            add(
                m.id,
                f"{p.entity.name}: {TRUTH_LABELS[m.truth_status]} · {m.title}",
                m.content[:350] + f" | Actual truth: {m.actual_truth or 'unknown'}",
                allowance // 6,
            )
    world = people.universe
    add(
        d.universe.id,
        world.universe_name,
        str(world.settings_summary) + " " + (world.description or ""),
        min(850, budget // 6),
    )
    world_limit = budget // 3
    for e in sorted(
        world.entities, key=lambda x: (x.id not in places, x.entity_type != "rule")
    ):
        if e.id in live:
            continue
        before = budget
        add(
            e.id,
            f"{e.entity_type} · {e.canon_status} · {e.name}",
            f"{e.summary or ''} {e.attributes}",
            min(world_limit, 650),
        )
        world_limit -= before - budget
    for i in ranked:
        section(i, min(2200, max(450, budget // 3)))
        if budget < 100:
            break
    return Context("\n".join(parts), sources)
