"""Turns an approved AI character suggestion into stored records."""

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.characters.schemas import ArcWrite, MemoryWrite, PerspectiveWrite, StateWrite
from app.characters.sections import SECTION_KEYS
from app.characters.service import (
    attach_profile,
    audit,
    create_item,
    get_character,
    get_profile,
    validate_section,
    write_perspective,
    write_sections,
)
from app.core.errors import AppError, ConflictError
from app.models.architect import UniverseEntity
from app.models.character import CharacterArc, CharacterMemory, CharacterState
from app.models.enums import (
    AISuggestionKind,
    CanonStatus,
    EntityOrigin,
    TruthStatus,
    VersionSource,
)
from app.models.universe import Universe


async def apply_profile(
    session: AsyncSession,
    character: UniverseEntity,
    profile: dict[str, Any],
    actor_user_id: UUID | None,
) -> None:
    await attach_profile(
        session,
        character,
        profile,
        actor_user_id=actor_user_id,
        source=VersionSource.AI_SUGGESTION,
    )


async def apply_perspectives(
    session: AsyncSession,
    *,
    universe: Universe,
    relationship_id: UUID,
    perspectives: list[dict[str, Any]],
    actor_user_id: UUID | None,
) -> None:
    for view in perspectives:
        await write_perspective(
            session,
            universe=universe,
            relationship_id=relationship_id,
            character_id=UUID(str(view["character_id"])),
            payload=PerspectiveWrite(
                feelings=view.get("feelings"), trust=view.get("trust")
            ),
            actor_user_id=actor_user_id,
        )


async def apply_character_suggestion(
    session: AsyncSession,
    *,
    universe: Universe,
    kind: AISuggestionKind,
    character_id: UUID,
    data: dict[str, Any],
    canon_status: CanonStatus,
    actor_user_id: UUID | None,
    can_approve: bool,
) -> UUID:
    character = await get_character(session, universe.id, character_id)
    if kind == AISuggestionKind.UPDATE_PROFILE:
        section = str(data.get("section"))
        if section not in SECTION_KEYS:
            raise AppError("invalid_profile", "Unknown profile section", 422)
        profile = await get_profile(session, character, lock=True)
        current = dict(getattr(profile, section))
        base = data.get("base") or {}
        values = validate_section(section, data.get("values") or {})
        if any(current.get(field) != base.get(field) for field in values):
            raise ConflictError(
                "suggestion_stale",
                "The profile changed after this suggestion was generated",
            )
        if section == "dimensions":
            values = {
                field: {**(current.get(field) or {}), **value}
                for field, value in values.items()
            }
        write_sections(
            session,
            profile,
            {section: validate_section(section, {**current, **values})},
            actor_user_id=actor_user_id,
            source=VersionSource.AI_SUGGESTION,
        )
        audit(
            session,
            universe,
            actor_user_id,
            "character.updated",
            character,
            sections=section,
        )
        await session.flush()
        return character.id

    async def add(model: type[Any], values: dict[str, Any]) -> Any:
        return await create_item(
            session,
            model,
            universe=universe,
            character=character,
            values=values,
            actor_user_id=actor_user_id,
            can_approve=can_approve,
            origin=EntityOrigin.AI,
        )

    try:
        if kind == AISuggestionKind.CREATE_MEMORY:
            memory = MemoryWrite.model_validate(data["memory"]).model_dump()
            if (
                canon_status == CanonStatus.CANON
                and memory["truth_status"] == TruthStatus.UNVERIFIED
            ):
                memory["truth_status"] = TruthStatus.CANON
            await add(CharacterMemory, memory)
        elif kind == AISuggestionKind.CREATE_ARC:
            arc_values = ArcWrite.model_validate(
                {**data["arc"], "canon_status": canon_status}
            ).model_dump()
            arc = await add(CharacterArc, arc_values)
            for state in data.get("states") or []:
                await add(
                    CharacterState,
                    StateWrite.model_validate({**state, "arc_id": arc.id}).model_dump(),
                )
    except (KeyError, TypeError, ValueError) as exc:
        raise AppError(
            "invalid_suggestion", "This suggestion no longer has a valid shape", 422
        ) from exc
    return character.id
