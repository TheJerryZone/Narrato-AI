"""Modular AI worldbuilding generation, suggestion validation, approval, and Q&A."""

import json
import re
import time
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.provider import LLMProvider
from app.ai.types import AIProviderError, CompletionRequest, Message
from app.characters.suggestions import (
    apply_character_suggestion,
    apply_perspectives,
    apply_profile,
)
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models.architect import AIGeneration, AISuggestion, UniverseEntity
from app.models.enums import (
    AIGenerationKind,
    AIGenerationStatus,
    AISuggestionKind,
    AISuggestionStatus,
    CanonStatus,
    EntityOrigin,
    EntityType,
    VersionSource,
)
from app.models.universe import Universe
from app.schemas.architect import (
    AskReference,
    AskRequest,
    AskResponse,
    BatchApproveError,
    BatchApproveResult,
    EntityCreate,
    EntityUpdate,
    GenerationCreate,
    GenerationDetail,
    GenerationRead,
    GenerationResponse,
    RelationshipCreate,
    SuggestionRead,
    UniverseSettingsWrite,
)
from app.services.audit_service import record_event
from app.services.universe_service import update_universe_settings
from app.universe.context import build_universe_context
from app.universe.entity_types import ALLOWED_PARENTS, ENTITY_ATTRIBUTE_MODELS
from app.universe.relationship_types import RELATIONSHIP_TYPES
from app.universe.service import (
    create_entity,
    create_relationship,
    get_entity,
    update_entity,
    validate_attributes,
)

MAX_ENTITIES_PER_GEN = 25
MAX_RELATIONSHIPS_PER_GEN = 40
MAX_UPDATES_PER_GEN = 10

ENTITY_REF_PATTERN = re.compile(
    r"\[E:([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\]"
)

KIND_GUIDANCE: dict[AIGenerationKind, str] = {
    AIGenerationKind.CONCEPT: (
        "Develop the universe's creative identity, central conflict, defining rules, "
        "and propose foundational worlds or settings refinements."
    ),
    AIGenerationKind.WORLD: (
        "Propose a cohesive set of worlds, continents, major regions, civilizations, "
        "foundational rules, and key relationships between them."
    ),
    AIGenerationKind.GEOGRAPHY: (
        "Propose structured geography: continents, regions, and memorable locations "
        "with parent links and route/border relationships."
    ),
    AIGenerationKind.CIVILIZATIONS: (
        "Propose distinct civilizations, cultures, languages, and political/trade/rivalry relationships."
    ),
    AIGenerationKind.HISTORY: (
        "Propose historical_period and historical_event entities with numeric sort_key values "
        "matching the universe calendar, plus occurred_at/participated_in/led_to relationships."
    ),
    AIGenerationKind.RULES: (
        "Propose world rules, magic_system, or technology_system entities with clear limitations, "
        "costs, and consequences."
    ),
    AIGenerationKind.ENVIRONMENT: (
        "Propose species, ecosystems, resources, and geographical/environmental phenomena."
    ),
    AIGenerationKind.RELATIONSHIPS: (
        "Propose meaningful relationships connecting existing entities in the universe."
    ),
    AIGenerationKind.CONSISTENCY: (
        "Inspect existing entities and propose targeted updates or clarifying rules/events "
        "to resolve gaps or contradictions."
    ),
    AIGenerationKind.QUESTION: "Answer the user's question strictly from universe context.",
}

GENERATION_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "entities": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "temp_key": {"type": "string"},
                    "entity_type": {"type": "string"},
                    "name": {"type": "string"},
                    "summary": {"type": "string"},
                    "description": {"type": "string"},
                    "parent_temp_key": {"type": "string", "nullable": True},
                    "parent_entity_id": {"type": "string", "nullable": True},
                    "sort_key": {"type": "number", "nullable": True},
                    "end_sort_key": {"type": "number", "nullable": True},
                    "display_date": {"type": "string", "nullable": True},
                    "importance": {"type": "integer", "nullable": True},
                    "attributes": {"type": "object"},
                    "rationale": {"type": "string"},
                },
                "required": ["temp_key", "entity_type", "name"],
            },
        },
        "relationships": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "source_temp_key": {"type": "string", "nullable": True},
                    "source_entity_id": {"type": "string", "nullable": True},
                    "target_temp_key": {"type": "string", "nullable": True},
                    "target_entity_id": {"type": "string", "nullable": True},
                    "relationship_type": {"type": "string"},
                    "label": {"type": "string", "nullable": True},
                    "description": {"type": "string", "nullable": True},
                    "rationale": {"type": "string"},
                },
                "required": ["relationship_type"],
            },
        },
        "updates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "entity_id": {"type": "string"},
                    "summary": {"type": "string", "nullable": True},
                    "description": {"type": "string", "nullable": True},
                    "rationale": {"type": "string"},
                },
                "required": ["entity_id"],
            },
        },
    },
    "required": ["entities", "relationships"],
}

ASK_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "suggestions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "temp_key": {"type": "string"},
                    "entity_type": {"type": "string"},
                    "name": {"type": "string"},
                    "summary": {"type": "string"},
                    "description": {"type": "string"},
                    "parent_entity_id": {"type": "string", "nullable": True},
                    "sort_key": {"type": "number", "nullable": True},
                    "display_date": {"type": "string", "nullable": True},
                    "rationale": {"type": "string"},
                },
                "required": ["entity_type", "name"],
            },
        },
    },
    "required": ["answer"],
}


def _gen_read(gen: AIGeneration) -> GenerationRead:
    return GenerationRead(
        id=gen.id,
        universe_id=gen.universe_id,
        kind=gen.kind,
        instruction=gen.instruction,
        provider=gen.provider,
        model=gen.model,
        status=gen.status,
        validation_issues=gen.validation_issues or [],
        error_code=gen.error_code,
        input_tokens=gen.input_tokens,
        output_tokens=gen.output_tokens,
        latency_ms=gen.latency_ms,
        requested_by_user_id=gen.requested_by_user_id,
        created_at=gen.created_at,
    )


def _sug_read(sug: AISuggestion) -> SuggestionRead:
    return SuggestionRead(
        id=sug.id,
        universe_id=sug.universe_id,
        generation_id=sug.generation_id,
        kind=sug.kind,
        temp_key=sug.temp_key,
        payload=sug.payload,
        edited_payload=sug.edited_payload,
        base_version=sug.base_version,
        status=sug.status,
        rationale=sug.rationale,
        reviewed_at=sug.reviewed_at,
        result_entity_id=sug.result_entity_id,
        result_relationship_id=sug.result_relationship_id,
        created_at=sug.created_at,
    )


def _parse_json(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("Expected JSON object")
    return parsed


def _filter_attributes(entity_type: EntityType, raw_attrs: Any) -> dict[str, Any]:
    if not isinstance(raw_attrs, dict):
        return {}
    model = ENTITY_ATTRIBUTE_MODELS[entity_type]
    allowed_fields = set(model.model_fields.keys())
    subset = {
        k: v for k, v in raw_attrs.items() if k in allowed_fields and v is not None
    }
    try:
        return validate_attributes(entity_type, subset)
    except AppError:
        return {}


async def run_generation(
    session: AsyncSession,
    *,
    provider: LLMProvider,
    universe: Universe,
    payload: GenerationCreate,
    actor_user_id: UUID | None,
) -> GenerationResponse:
    context = await build_universe_context(
        session,
        universe,
        focus_entity_ids=payload.focus_entity_ids,
        query=payload.instruction,
    )
    existing_entities = {
        row.id: row
        for row in await session.scalars(
            select(UniverseEntity).where(
                UniverseEntity.universe_id == universe.id,
                UniverseEntity.deleted_at.is_(None),
            )
        )
    }

    target_count = payload.count or 5
    allowed_entity_types = ", ".join(e.value for e in EntityType)
    allowed_rel_types = ", ".join(RELATIONSHIP_TYPES.keys())
    system = (
        "You are NARRATO's Universe Architect engine. Return ONLY valid JSON matching the requested schema. "
        "Every item is a proposal for human approval, never direct canon. "
        f"Valid entity_type values: {allowed_entity_types}. "
        f"Valid relationship_type values: {allowed_rel_types}. "
        "For continent/region/location entities, set parent_entity_id to an existing valid parent UUID "
        "or parent_temp_key to a temp_key of a world/continent/region you create in the same response. "
        "For historical_period and historical_event, always provide a numeric sort_key and a display_date."
    )
    user_parts = [
        context.to_prompt(),
        "",
        f"TASK ({payload.kind.value}): {KIND_GUIDANCE[payload.kind]}",
        f"Propose up to {target_count} high-craft structured entities and relevant relationships.",
    ]
    if payload.target_parent_id and payload.target_parent_id in existing_entities:
        parent = existing_entities[payload.target_parent_id]
        user_parts.append(
            f"Preferred parent entity: {parent.name} ({parent.entity_type.value}, id={parent.id})."
        )
    if payload.instruction:
        user_parts.append(f"Creator direction: {payload.instruction}")

    started = time.monotonic()
    try:
        completion = await provider.complete(
            CompletionRequest(
                messages=(Message(role="user", content="\n".join(user_parts)),),
                system=system,
                temperature=0.7,
                max_tokens=4096,
                response_mime_type="application/json",
                response_schema=GENERATION_JSON_SCHEMA,
            )
        )
        latency_ms = int((time.monotonic() - started) * 1000)
    except AIProviderError as exc:
        latency_ms = int((time.monotonic() - started) * 1000)
        failed = AIGeneration(
            organization_id=universe.organization_id,
            universe_id=universe.id,
            requested_by_user_id=actor_user_id,
            kind=payload.kind,
            instruction=payload.instruction,
            input=payload.model_dump(mode="json"),
            source_context=context.source_metadata(),
            provider=provider.name,
            model=getattr(provider, "default_model", "unknown"),
            status=AIGenerationStatus.FAILED,
            error_code=exc.code,
            latency_ms=latency_ms,
        )
        session.add(failed)
        await session.commit()
        raise AppError(
            exc.code,
            str(exc),
            502,
            details=[{"generation_id": str(failed.id)}],
        ) from exc

    try:
        parsed = _parse_json(completion.content)
    except (json.JSONDecodeError, ValueError) as exc:
        failed = AIGeneration(
            organization_id=universe.organization_id,
            universe_id=universe.id,
            requested_by_user_id=actor_user_id,
            kind=payload.kind,
            instruction=payload.instruction,
            input=payload.model_dump(mode="json"),
            source_context=context.source_metadata(),
            provider=completion.provider,
            model=completion.model,
            status=AIGenerationStatus.FAILED,
            output_text=completion.content[:100_000],
            error_code="ai_output_invalid",
            input_tokens=completion.input_tokens,
            output_tokens=completion.output_tokens,
            latency_ms=latency_ms,
        )
        session.add(failed)
        await session.commit()
        raise AppError(
            "ai_output_invalid",
            "AI returned malformed JSON output",
            502,
            details=[{"generation_id": str(failed.id)}],
        ) from exc

    issues: list[dict[str, str]] = []
    generation = AIGeneration(
        organization_id=universe.organization_id,
        universe_id=universe.id,
        requested_by_user_id=actor_user_id,
        kind=payload.kind,
        instruction=payload.instruction,
        input=payload.model_dump(mode="json"),
        source_context=context.source_metadata(),
        provider=completion.provider,
        model=completion.model,
        status=AIGenerationStatus.SUCCEEDED,
        output_text=completion.content[:100_000],
        parsed_output=parsed,
        validation_issues=issues,
        input_tokens=completion.input_tokens,
        output_tokens=completion.output_tokens,
        latency_ms=latency_ms,
    )
    session.add(generation)
    await session.flush()

    suggestions: list[AISuggestion] = []
    temp_key_to_sug: dict[str, tuple[AISuggestion, EntityType]] = {}

    raw_entities = parsed.get("entities") or []
    if not isinstance(raw_entities, list):
        raw_entities = []
    for idx, item in enumerate(raw_entities[:MAX_ENTITIES_PER_GEN]):
        if not isinstance(item, dict):
            issues.append({"item": f"entities[{idx}]", "reason": "not an object"})
            continue
        try:
            etype = EntityType(str(item.get("entity_type", "")).strip())
        except ValueError:
            issues.append({"item": f"entities[{idx}]", "reason": "unknown entity_type"})
            continue
        name = str(item.get("name") or "").strip()[:160]
        if not name:
            issues.append({"item": f"entities[{idx}]", "reason": "missing name"})
            continue

        parent_ref: dict[str, str] | None = None
        parent_type: EntityType | None = None
        raw_parent_id = item.get("parent_entity_id")
        raw_parent_temp = item.get("parent_temp_key")
        if raw_parent_id:
            try:
                pid = UUID(str(raw_parent_id))
            except ValueError:
                pid = None
            if pid and pid in existing_entities:
                parent_type = existing_entities[pid].entity_type
                parent_ref = {"entity_id": str(pid)}
        elif raw_parent_temp and str(raw_parent_temp) in temp_key_to_sug:
            parent_sug, ptype = temp_key_to_sug[str(raw_parent_temp)]
            parent_type = ptype
            parent_ref = {"suggestion_id": str(parent_sug.id)}

        if parent_type not in ALLOWED_PARENTS[etype]:
            # Fallback: try target_parent_id if compatible
            if (
                payload.target_parent_id
                and payload.target_parent_id in existing_entities
                and existing_entities[payload.target_parent_id].entity_type
                in ALLOWED_PARENTS[etype]
            ):
                parent_ref = {"entity_id": str(payload.target_parent_id)}
            elif None in ALLOWED_PARENTS[etype]:
                parent_ref = None
            else:
                issues.append(
                    {
                        "item": f"entities[{idx}] ({name})",
                        "reason": f"invalid or missing parent for {etype.value}",
                    }
                )
                continue

        sort_key = item.get("sort_key")
        if etype in (EntityType.HISTORICAL_EVENT, EntityType.HISTORICAL_PERIOD):
            if not isinstance(sort_key, int | float):
                sort_key = float(idx * 10)
        else:
            sort_key = float(sort_key) if isinstance(sort_key, int | float) else None

        end_sort_key = item.get("end_sort_key")
        if (
            isinstance(end_sort_key, int | float)
            and sort_key is not None
            and end_sort_key >= sort_key
        ):
            end_sort_key = float(end_sort_key)
        else:
            end_sort_key = None

        importance = item.get("importance")
        if not isinstance(importance, int) or not (1 <= importance <= 5):
            importance = None

        attrs = _filter_attributes(etype, item.get("attributes"))
        temp_key = str(item.get("temp_key") or f"e{idx}")[:40]
        sug = AISuggestion(
            organization_id=universe.organization_id,
            universe_id=universe.id,
            generation_id=generation.id,
            kind=AISuggestionKind.CREATE_ENTITY,
            temp_key=temp_key,
            payload={
                "entity_type": etype.value,
                "name": name,
                "summary": (str(item.get("summary") or "").strip()[:500] or None),
                "description": (
                    str(item.get("description") or "").strip()[:20000] or None
                ),
                "parent": parent_ref,
                "attributes": attrs,
                "sort_key": sort_key,
                "end_sort_key": end_sort_key,
                "display_date": (
                    str(item.get("display_date") or "").strip()[:120] or None
                ),
                "importance": importance,
            },
            rationale=(str(item.get("rationale") or "").strip()[:1000] or None),
            status=AISuggestionStatus.PENDING,
        )
        session.add(sug)
        await session.flush()
        suggestions.append(sug)
        temp_key_to_sug[temp_key] = (sug, etype)

    raw_rels = parsed.get("relationships") or []
    if not isinstance(raw_rels, list):
        raw_rels = []
    for idx, item in enumerate(raw_rels[:MAX_RELATIONSHIPS_PER_GEN]):
        if not isinstance(item, dict):
            continue
        rtype = str(item.get("relationship_type") or "").strip()
        spec = RELATIONSHIP_TYPES.get(rtype)
        if spec is None:
            issues.append(
                {"item": f"relationships[{idx}]", "reason": "unknown relationship_type"}
            )
            continue

        def _resolve_end(
            rel_item: dict[str, Any], eid_key: str, tk_key: str
        ) -> tuple[dict[str, str] | None, EntityType | None]:
            raw_eid = rel_item.get(eid_key)
            if raw_eid:
                try:
                    uid = UUID(str(raw_eid))
                except ValueError:
                    uid = None
                if uid and uid in existing_entities:
                    return {"entity_id": str(uid)}, existing_entities[uid].entity_type
            raw_tk = rel_item.get(tk_key)
            if raw_tk and str(raw_tk) in temp_key_to_sug:
                s, et = temp_key_to_sug[str(raw_tk)]
                return {"suggestion_id": str(s.id)}, et
            return None, None

        src_ref, src_type = _resolve_end(item, "source_entity_id", "source_temp_key")
        tgt_ref, tgt_type = _resolve_end(item, "target_entity_id", "target_temp_key")
        if (
            src_ref is None
            or tgt_ref is None
            or src_ref == tgt_ref
            or src_type is None
            or tgt_type is None
        ):
            issues.append(
                {
                    "item": f"relationships[{idx}]",
                    "reason": "unresolved or identical endpoints",
                }
            )
            continue
        src_ok = spec.source_types is None or src_type in spec.source_types
        tgt_ok = spec.target_types is None or tgt_type in spec.target_types
        if spec.directional:
            valid = src_ok and tgt_ok
        else:
            valid = (src_ok and tgt_ok) or (
                (spec.source_types is None or tgt_type in spec.source_types)
                and (spec.target_types is None or src_type in spec.target_types)
            )
        if not valid:
            issues.append(
                {"item": f"relationships[{idx}]", "reason": "endpoint type mismatch"}
            )
            continue
        label = str(item.get("label") or "").strip()[:80] or None
        if spec.requires_label and not label:
            label = "Related"

        sug = AISuggestion(
            organization_id=universe.organization_id,
            universe_id=universe.id,
            generation_id=generation.id,
            kind=AISuggestionKind.CREATE_RELATIONSHIP,
            payload={
                "source": src_ref,
                "target": tgt_ref,
                "relationship_type": rtype,
                "label": label,
                "description": (
                    str(item.get("description") or "").strip()[:4000] or None
                ),
            },
            rationale=(str(item.get("rationale") or "").strip()[:1000] or None),
            status=AISuggestionStatus.PENDING,
        )
        session.add(sug)
        await session.flush()
        suggestions.append(sug)

    if payload.kind in (AIGenerationKind.CONCEPT, AIGenerationKind.CONSISTENCY):
        raw_updates = parsed.get("updates") or []
        if isinstance(raw_updates, list):
            for idx, item in enumerate(raw_updates[:MAX_UPDATES_PER_GEN]):
                if not isinstance(item, dict):
                    continue
                try:
                    eid = UUID(str(item.get("entity_id") or ""))
                except ValueError:
                    continue
                target = existing_entities.get(eid)
                if target is None:
                    issues.append(
                        {"item": f"updates[{idx}]", "reason": "target entity not found"}
                    )
                    continue
                fields: dict[str, Any] = {}
                if item.get("summary"):
                    fields["summary"] = str(item["summary"]).strip()[:500]
                if item.get("description"):
                    fields["description"] = str(item["description"]).strip()[:20000]
                if not fields:
                    continue
                sug = AISuggestion(
                    organization_id=universe.organization_id,
                    universe_id=universe.id,
                    generation_id=generation.id,
                    kind=AISuggestionKind.UPDATE_ENTITY,
                    payload={"target_entity_id": str(target.id), **fields},
                    base_version=target.version,
                    rationale=(str(item.get("rationale") or "").strip()[:1000] or None),
                    status=AISuggestionStatus.PENDING,
                )
                session.add(sug)
                await session.flush()
                suggestions.append(sug)

    generation.validation_issues = issues
    record_event(
        session,
        organization_id=universe.organization_id,
        workspace_id=universe.workspace_id,
        actor_user_id=actor_user_id,
        action="ai.generation_requested",
        target_type="universe",
        target_id=universe.id,
        metadata={
            "universe_id": str(universe.id),
            "kind": payload.kind.value,
            "suggestion_count": len(suggestions),
        },
    )
    await session.commit()
    return GenerationResponse(
        generation=_gen_read(generation),
        suggestions=[_sug_read(s) for s in suggestions],
    )


async def ask_universe_intelligence(
    session: AsyncSession,
    *,
    provider: LLMProvider,
    universe: Universe,
    payload: AskRequest,
    actor_user_id: UUID | None,
) -> AskResponse:
    context = await build_universe_context(
        session,
        universe,
        focus_entity_ids=payload.focus_entity_ids,
        query=payload.question,
    )
    allowed_entity_types = ", ".join(e.value for e in EntityType)
    system = (
        "You are NARRATO's Universe Intelligence assistant. Answer the creator's question using ONLY "
        "the provided universe context. Cite existing entities inline as [E:<uuid>]. "
        "Distinguish clearly between existing canon/draft records and new creative ideas. "
        f"Optionally include structured entity proposals in `suggestions` (valid entity_type: {allowed_entity_types}). "
        "Return ONLY valid JSON matching the schema."
    )
    started = time.monotonic()
    try:
        completion = await provider.complete(
            CompletionRequest(
                messages=(
                    Message(
                        role="user",
                        content=f"{context.to_prompt()}\n\nCREATOR QUESTION:\n{payload.question}",
                    ),
                ),
                system=system,
                temperature=0.5,
                max_tokens=2048,
                response_mime_type="application/json",
                response_schema=ASK_JSON_SCHEMA,
            )
        )
        latency_ms = int((time.monotonic() - started) * 1000)
    except AIProviderError as exc:
        latency_ms = int((time.monotonic() - started) * 1000)
        failed = AIGeneration(
            organization_id=universe.organization_id,
            universe_id=universe.id,
            requested_by_user_id=actor_user_id,
            kind=AIGenerationKind.QUESTION,
            instruction=payload.question,
            input=payload.model_dump(mode="json"),
            source_context=context.source_metadata(),
            provider=provider.name,
            model=getattr(provider, "default_model", "unknown"),
            status=AIGenerationStatus.FAILED,
            error_code=exc.code,
            latency_ms=latency_ms,
        )
        session.add(failed)
        await session.commit()
        raise AppError(
            exc.code, str(exc), 502, details=[{"generation_id": str(failed.id)}]
        ) from exc

    try:
        parsed = _parse_json(completion.content)
        answer = str(parsed.get("answer") or "").strip()[:8000]
        if not answer:
            raise ValueError("Empty answer")
    except (json.JSONDecodeError, ValueError) as exc:
        failed = AIGeneration(
            organization_id=universe.organization_id,
            universe_id=universe.id,
            requested_by_user_id=actor_user_id,
            kind=AIGenerationKind.QUESTION,
            instruction=payload.question,
            input=payload.model_dump(mode="json"),
            source_context=context.source_metadata(),
            provider=completion.provider,
            model=completion.model,
            status=AIGenerationStatus.FAILED,
            output_text=completion.content[:100_000],
            error_code="ai_output_invalid",
            input_tokens=completion.input_tokens,
            output_tokens=completion.output_tokens,
            latency_ms=latency_ms,
        )
        session.add(failed)
        await session.commit()
        raise AppError(
            "ai_output_invalid", "AI returned malformed response", 502
        ) from exc

    context_map = context.entity_map
    references: list[AskReference] = []
    seen_refs: set[UUID] = set()
    issues: list[dict[str, str]] = []
    for match in ENTITY_REF_PATTERN.findall(answer):
        try:
            uid = UUID(match)
        except ValueError:
            continue
        if uid in context_map:
            if uid not in seen_refs:
                seen_refs.add(uid)
                ent = context_map[uid]
                references.append(
                    AskReference(
                        entity_id=ent.id, name=ent.name, entity_type=ent.entity_type
                    )
                )
        else:
            issues.append({"reference": match, "reason": "unknown entity id dropped"})

    generation = AIGeneration(
        organization_id=universe.organization_id,
        universe_id=universe.id,
        requested_by_user_id=actor_user_id,
        kind=AIGenerationKind.QUESTION,
        instruction=payload.question,
        input=payload.model_dump(mode="json"),
        source_context=context.source_metadata(),
        provider=completion.provider,
        model=completion.model,
        status=AIGenerationStatus.SUCCEEDED,
        output_text=completion.content[:100_000],
        parsed_output=parsed,
        validation_issues=issues,
        input_tokens=completion.input_tokens,
        output_tokens=completion.output_tokens,
        latency_ms=latency_ms,
    )
    session.add(generation)
    await session.flush()

    created_suggestions: list[AISuggestion] = []
    raw_sugs = parsed.get("suggestions") or []
    if isinstance(raw_sugs, list):
        for idx, item in enumerate(raw_sugs[:10]):
            if not isinstance(item, dict):
                continue
            try:
                etype = EntityType(str(item.get("entity_type") or ""))
            except ValueError:
                continue
            name = str(item.get("name") or "").strip()[:160]
            if not name:
                continue
            parent_ref = None
            raw_pid = item.get("parent_entity_id")
            if raw_pid:
                try:
                    pid = UUID(str(raw_pid))
                except ValueError:
                    pid = None
                if (
                    pid
                    and pid in context_map
                    and context_map[pid].entity_type in ALLOWED_PARENTS[etype]
                ):
                    parent_ref = {"entity_id": str(pid)}
            if parent_ref is None and None not in ALLOWED_PARENTS[etype]:
                continue
            sort_key = item.get("sort_key")
            if etype in (
                EntityType.HISTORICAL_EVENT,
                EntityType.HISTORICAL_PERIOD,
            ) and not isinstance(sort_key, int | float):
                sort_key = 0.0
            sug = AISuggestion(
                organization_id=universe.organization_id,
                universe_id=universe.id,
                generation_id=generation.id,
                kind=AISuggestionKind.CREATE_ENTITY,
                temp_key=str(item.get("temp_key") or f"q{idx}")[:40],
                payload={
                    "entity_type": etype.value,
                    "name": name,
                    "summary": (str(item.get("summary") or "").strip()[:500] or None),
                    "description": (
                        str(item.get("description") or "").strip()[:20000] or None
                    ),
                    "parent": parent_ref,
                    "attributes": {},
                    "sort_key": sort_key,
                    "display_date": (
                        str(item.get("display_date") or "").strip()[:120] or None
                    ),
                },
                rationale=(str(item.get("rationale") or "").strip()[:1000] or None),
                status=AISuggestionStatus.PENDING,
            )
            session.add(sug)
            await session.flush()
            created_suggestions.append(sug)

    await session.commit()
    return AskResponse(
        generation_id=generation.id,
        answer=answer,
        references=references,
        suggestions=[_sug_read(s) for s in created_suggestions],
    )


async def _resolve_ref(
    session: AsyncSession, universe_id: UUID, ref: dict[str, Any] | None
) -> UUID | None:
    if not ref:
        return None
    if "entity_id" in ref and ref["entity_id"]:
        return UUID(str(ref["entity_id"]))
    if "suggestion_id" in ref and ref["suggestion_id"]:
        dep_id = UUID(str(ref["suggestion_id"]))
        dep = await session.scalar(
            select(AISuggestion).where(
                AISuggestion.id == dep_id, AISuggestion.universe_id == universe_id
            )
        )
        if (
            dep is None
            or dep.status != AISuggestionStatus.APPROVED
            or dep.result_entity_id is None
        ):
            raise ConflictError(
                "dependency_pending",
                f"Approve referenced suggestion {dep_id} first",
            )
        return dep.result_entity_id
    return None


async def _apply_suggestion(
    session: AsyncSession,
    *,
    universe: Universe,
    sug: AISuggestion,
    edited_payload: dict[str, Any] | None,
    canon_status: CanonStatus,
    actor_user_id: UUID | None,
    can_approve: bool,
    commit_on_stale: bool = True,
) -> None:
    if sug.status != AISuggestionStatus.PENDING:
        raise ConflictError(
            "suggestion_not_pending",
            f"Suggestion is already {sug.status.value}",
        )
    data = dict(sug.payload)
    if edited_payload:
        data.update(edited_payload)
        sug.edited_payload = edited_payload

    if sug.kind == AISuggestionKind.CREATE_ENTITY:
        parent_id = await _resolve_ref(session, universe.id, data.get("parent"))
        created = await create_entity(
            session,
            universe=universe,
            payload=EntityCreate(
                entity_type=EntityType(data["entity_type"]),
                name=data["name"],
                summary=data.get("summary"),
                description=data.get("description"),
                parent_id=parent_id,
                attributes=data.get("attributes") or {},
                canon_status=canon_status,
                importance=data.get("importance"),
                sort_key=data.get("sort_key"),
                end_sort_key=data.get("end_sort_key"),
                display_date=data.get("display_date"),
            ),
            actor_user_id=actor_user_id,
            can_approve=can_approve,
            origin=EntityOrigin.AI,
            source=VersionSource.AI_SUGGESTION,
            suggestion_id=sug.id,
        )
        sug.result_entity_id = created.id
        if created.entity_type == EntityType.CHARACTER and data.get("profile"):
            await apply_profile(session, created, data["profile"], actor_user_id)
    elif sug.kind == AISuggestionKind.UPDATE_ENTITY:
        target_id = UUID(str(data["target_entity_id"]))
        target = await get_entity(session, universe.id, target_id, lock=True)
        if sug.base_version is not None and target.version != sug.base_version:
            if commit_on_stale:
                sug.status = AISuggestionStatus.SUPERSEDED
                await session.commit()
            raise ConflictError(
                "suggestion_stale",
                "The target entity changed after this suggestion was generated",
            )
        updated = await update_entity(
            session,
            universe=universe,
            entity_id=target_id,
            payload=EntityUpdate(
                expected_version=target.version,
                name=data.get("name"),
                summary=data.get("summary"),
                description=data.get("description"),
                attributes=data.get("attributes"),
                canon_status=canon_status
                if canon_status != CanonStatus.DRAFT
                else None,
            ),
            actor_user_id=actor_user_id,
            can_approve=can_approve,
            source=VersionSource.AI_SUGGESTION,
            suggestion_id=sug.id,
        )
        sug.result_entity_id = updated.id
    elif sug.kind == AISuggestionKind.CREATE_RELATIONSHIP:
        src_id = await _resolve_ref(session, universe.id, data.get("source"))
        tgt_id = await _resolve_ref(session, universe.id, data.get("target"))
        if src_id is None or tgt_id is None:
            raise AppError("invalid_relationship", "Missing endpoints", 422)
        created_rel = await create_relationship(
            session,
            universe=universe,
            payload=RelationshipCreate(
                source_entity_id=src_id,
                target_entity_id=tgt_id,
                relationship_type=data["relationship_type"],
                label=data.get("label"),
                description=data.get("description"),
                canon_status=canon_status,
            ),
            actor_user_id=actor_user_id,
            can_approve=can_approve,
            origin=EntityOrigin.AI,
            source=VersionSource.AI_SUGGESTION,
            suggestion_id=sug.id,
        )
        sug.result_relationship_id = created_rel.id
        await apply_perspectives(
            session,
            universe=universe,
            relationship_id=created_rel.id,
            perspectives=data.get("perspectives") or [],
            actor_user_id=actor_user_id,
        )
    elif sug.kind == AISuggestionKind.UPDATE_SETTINGS:
        await update_universe_settings(
            session,
            universe=universe,
            payload=UniverseSettingsWrite.model_validate(data),
            actor_user_id=actor_user_id,
            commit=False,
        )
    else:
        try:
            sug.result_entity_id = await apply_character_suggestion(
                session,
                universe=universe,
                kind=sug.kind,
                character_id=UUID(str(sug.payload["character_id"])),
                data={**data, "base": sug.payload.get("base")},
                canon_status=canon_status,
                actor_user_id=actor_user_id,
                can_approve=can_approve,
            )
        except ConflictError as exc:
            if exc.code == "suggestion_stale" and commit_on_stale:
                sug.status = AISuggestionStatus.SUPERSEDED
                await session.commit()
            raise

    sug.status = AISuggestionStatus.APPROVED
    sug.reviewed_by_user_id = actor_user_id
    sug.reviewed_at = datetime.now(UTC)
    record_event(
        session,
        organization_id=universe.organization_id,
        workspace_id=universe.workspace_id,
        actor_user_id=actor_user_id,
        action="suggestion.approved",
        target_type="ai_suggestion",
        target_id=sug.id,
        metadata={"universe_id": str(universe.id), "kind": sug.kind.value},
    )


async def approve_suggestion(
    session: AsyncSession,
    *,
    universe: Universe,
    suggestion_id: UUID,
    edited_payload: dict[str, Any] | None,
    canon_status: CanonStatus,
    actor_user_id: UUID | None,
    can_approve: bool,
) -> SuggestionRead:
    sug = await session.scalar(
        select(AISuggestion)
        .where(
            AISuggestion.id == suggestion_id,
            AISuggestion.universe_id == universe.id,
        )
        .with_for_update()
    )
    if sug is None:
        raise NotFoundError("suggestion_not_found", "Suggestion not found")
    await _apply_suggestion(
        session,
        universe=universe,
        sug=sug,
        edited_payload=edited_payload,
        canon_status=canon_status,
        actor_user_id=actor_user_id,
        can_approve=can_approve,
    )
    await session.commit()
    await session.refresh(sug)
    return _sug_read(sug)


async def approve_suggestions_batch(
    session: AsyncSession,
    *,
    universe: Universe,
    suggestion_ids: list[UUID],
    canon_status: CanonStatus,
    actor_user_id: UUID | None,
    can_approve: bool,
) -> BatchApproveResult:
    rows = list(
        await session.scalars(
            select(AISuggestion)
            .where(
                AISuggestion.universe_id == universe.id,
                AISuggestion.id.in_(suggestion_ids),
            )
            .with_for_update()
        )
    )
    by_id = {row.id: row for row in rows}
    missing = [sid for sid in suggestion_ids if sid not in by_id]
    if missing:
        raise NotFoundError(
            "suggestion_not_found", f"Suggestion not found: {missing[0]}"
        )

    # Dependency sort: entities before relationships, parents before children
    def _deps(sug: AISuggestion) -> set[UUID]:
        deps: set[UUID] = set()
        for key in ("parent", "source", "target"):
            ref = (sug.payload or {}).get(key)
            if isinstance(ref, dict) and ref.get("suggestion_id"):
                try:
                    did = UUID(str(ref["suggestion_id"]))
                except ValueError:
                    continue
                if did in by_id:
                    deps.add(did)
        return deps

    ordered: list[AISuggestion] = []
    remaining = list(rows)
    placed: set[UUID] = set()
    while remaining:
        progressed = False
        next_rem: list[AISuggestion] = []
        for s in remaining:
            if _deps(s).issubset(placed):
                ordered.append(s)
                placed.add(s.id)
                progressed = True
            else:
                next_rem.append(s)
        if not progressed:
            ordered.extend(next_rem)
            break
        remaining = next_rem

    applied: list[UUID] = []
    errors: list[BatchApproveError] = []
    for sug in ordered:
        try:
            await _apply_suggestion(
                session,
                universe=universe,
                sug=sug,
                edited_payload=None,
                canon_status=canon_status,
                actor_user_id=actor_user_id,
                can_approve=can_approve,
                commit_on_stale=False,
            )
            applied.append(sug.id)
        except AppError as exc:
            errors.append(
                BatchApproveError(
                    suggestion_id=sug.id, code=exc.code, message=exc.message
                )
            )
    if errors:
        universe_id = universe.id
        await session.rollback()
        stale_ids = [
            err.suggestion_id for err in errors if err.code == "suggestion_stale"
        ]
        if stale_ids:
            stale_rows = list(
                await session.scalars(
                    select(AISuggestion)
                    .where(
                        AISuggestion.universe_id == universe_id,
                        AISuggestion.id.in_(stale_ids),
                        AISuggestion.status == AISuggestionStatus.PENDING,
                    )
                    .with_for_update()
                )
            )
            for stale_row in stale_rows:
                stale_row.status = AISuggestionStatus.SUPERSEDED
            await session.commit()
        raise AppError(
            "batch_approve_failed",
            "One or more suggestions could not be approved",
            409,
            details=[err.model_dump(mode="json") for err in errors],
        )
    await session.commit()
    return BatchApproveResult(applied=applied, errors=[])


async def reject_suggestion(
    session: AsyncSession,
    *,
    universe: Universe,
    suggestion_id: UUID,
    note: str | None,
    actor_user_id: UUID | None,
) -> SuggestionRead:
    sug = await session.scalar(
        select(AISuggestion)
        .where(
            AISuggestion.id == suggestion_id,
            AISuggestion.universe_id == universe.id,
        )
        .with_for_update()
    )
    if sug is None:
        raise NotFoundError("suggestion_not_found", "Suggestion not found")
    if sug.status != AISuggestionStatus.PENDING:
        raise ConflictError(
            "suggestion_not_pending", f"Suggestion is already {sug.status.value}"
        )
    sug.status = AISuggestionStatus.REJECTED
    sug.reviewed_by_user_id = actor_user_id
    sug.reviewed_at = datetime.now(UTC)
    sug.review_note = note
    record_event(
        session,
        organization_id=universe.organization_id,
        workspace_id=universe.workspace_id,
        actor_user_id=actor_user_id,
        action="suggestion.rejected",
        target_type="ai_suggestion",
        target_id=sug.id,
        metadata={"universe_id": str(universe.id)},
    )
    await session.commit()
    await session.refresh(sug)
    return _sug_read(sug)


async def list_generations(
    session: AsyncSession,
    universe_id: UUID,
    *,
    kind: AIGenerationKind | None = None,
    limit: int = 20,
) -> list[GenerationRead]:
    query = select(AIGeneration).where(AIGeneration.universe_id == universe_id)
    if kind is not None:
        query = query.where(AIGeneration.kind == kind)
    rows = await session.scalars(
        query.order_by(AIGeneration.created_at.desc()).limit(limit)
    )
    return [_gen_read(row) for row in rows]


async def get_generation_detail(
    session: AsyncSession, universe_id: UUID, generation_id: UUID
) -> GenerationDetail:
    gen = await session.scalar(
        select(AIGeneration).where(
            AIGeneration.id == generation_id, AIGeneration.universe_id == universe_id
        )
    )
    if gen is None:
        raise NotFoundError("generation_not_found", "Generation not found")
    sugs = await session.scalars(
        select(AISuggestion)
        .where(AISuggestion.generation_id == gen.id)
        .order_by(AISuggestion.created_at.asc())
    )
    return GenerationDetail(
        **_gen_read(gen).model_dump(),
        suggestions=[_sug_read(s) for s in sugs],
    )


async def list_suggestions(
    session: AsyncSession,
    universe_id: UUID,
    *,
    status: AISuggestionStatus | None = None,
    generation_id: UUID | None = None,
) -> list[SuggestionRead]:
    query = select(AISuggestion).where(AISuggestion.universe_id == universe_id)
    if status is not None:
        query = query.where(AISuggestion.status == status)
    if generation_id is not None:
        query = query.where(AISuggestion.generation_id == generation_id)
    rows = await session.scalars(
        query.order_by(AISuggestion.created_at.desc()).limit(100)
    )
    return [_sug_read(row) for row in rows]
