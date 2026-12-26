"""Generates an unapproved visual reference from the stored appearance."""

import json
import time
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.images import ImageProvider, ReferenceImage
from app.ai.types import AIProviderError
from app.characters.schemas import ImageRequest, VisualReferenceRead
from app.characters.service import create_item, get_character, get_profile, read_row
from app.core.errors import AppError
from app.models.architect import AIGeneration, UniverseAsset
from app.models.character import CharacterVisualReference
from app.models.enums import (
    AIGenerationKind,
    AIGenerationStatus,
    AssetKind,
    EntityOrigin,
)
from app.models.universe import Universe
from app.storage.base import AssetStorage
from app.universe.asset_service import upload_asset

FRAMING = {
    "primary": "definitive portrait, waist up",
    "face": "close facial study, neutral light",
    "full_body": "full body, head to feet in frame",
    "outfit": "full body outfit study",
    "expression": "close facial expression study",
    "alternate": "alternate look",
}


async def generate_reference(
    session: AsyncSession,
    *,
    provider: ImageProvider,
    storage: AssetStorage,
    universe: Universe,
    character_id: UUID,
    payload: ImageRequest,
    actor_user_id: UUID | None,
) -> VisualReferenceRead:
    character = await get_character(session, universe.id, character_id)
    profile = await get_profile(session, character)
    chosen = list(
        await session.execute(
            select(CharacterVisualReference, UniverseAsset)
            .join(UniverseAsset, UniverseAsset.id == CharacterVisualReference.asset_id)
            .where(
                CharacterVisualReference.id.in_(payload.reference_ids),
                CharacterVisualReference.character_id == character_id,
                CharacterVisualReference.approved,
                CharacterVisualReference.deleted_at.is_(None),
                UniverseAsset.deleted_at.is_(None),
            )
        )
    )
    if len(chosen) != len(set(payload.reference_ids)):
        raise AppError(
            "invalid_reference", "Only this character's approved references work", 422
        )
    if not profile.appearance and not chosen and not payload.instructions:
        raise AppError(
            "appearance_required",
            "Describe the character's appearance or pick a reference first",
            422,
        )
    lines = [
        f"Character reference image of {character.name}: {FRAMING[payload.slot.value]}.",
        f"Appearance: {json.dumps(profile.appearance, ensure_ascii=False)}",
    ]
    if payload.look_label:
        lines.append(f"Look: {payload.look_label}")
    if chosen:
        lines.append(
            "The attached images show this same person. Keep their identity: face, proportions, "
            "markings. Change only what the look or direction asks for."
        )
        lines.extend(
            f"Instructions for attached image {n}: {reference.generation_instructions}"
            for n, (reference, _) in enumerate(chosen, 1)
            if reference.generation_instructions
        )
    if payload.instructions:
        lines.append(f"Direction: {payload.instructions}")
    lines.append("One figure, plain background, no text or watermark.")
    prompt = "\n".join(lines)
    images = [
        ReferenceImage(storage.get(asset.storage_key), asset.content_type)
        for _, asset in chosen
    ]
    await session.commit()

    generation = AIGeneration(
        organization_id=universe.organization_id,
        universe_id=universe.id,
        requested_by_user_id=actor_user_id,
        kind=AIGenerationKind.CHARACTER_IMAGE,
        instruction=payload.instructions,
        input={
            **payload.model_dump(mode="json"),
            "character_id": str(character_id),
            "prompt": prompt,
        },
        source_context={
            "profile_version": profile.version,
            "reference_ids": [str(i) for i in payload.reference_ids],
        },
        provider=provider.name,
        model=provider.model,
        status=AIGenerationStatus.SUCCEEDED,
        validation_issues=[],
    )
    started = time.monotonic()
    try:
        image = await provider.generate(prompt, images)
    except AIProviderError as exc:
        generation.status = AIGenerationStatus.FAILED
        generation.error_code = exc.code
        generation.latency_ms = int((time.monotonic() - started) * 1000)
        session.add(generation)
        await session.commit()
        raise AppError(
            exc.code, str(exc), 502, [{"generation_id": str(generation.id)}]
        ) from exc
    generation.latency_ms = int((time.monotonic() - started) * 1000)
    session.add(generation)
    asset = await upload_asset(
        session,
        storage=storage,
        universe=universe,
        data=image.data,
        filename=f"{character.name} {payload.slot.value}",
        content_type=image.content_type,
        kind=AssetKind.REFERENCE_ART,
        title=f"{character.name}: {payload.look_label or payload.slot.value}",
        description=None,
        entity_id=character_id,
        actor_user_id=actor_user_id,
    )
    generation.parsed_output = {"asset_id": str(asset.id)}
    row = await create_item(
        session,
        CharacterVisualReference,
        universe=universe,
        character=character,
        values={
            "asset_id": asset.id,
            "slot": payload.slot,
            "look_label": payload.look_label,
            "generation_instructions": payload.instructions,
            "generation_id": generation.id,
        },
        actor_user_id=actor_user_id,
        can_approve=False,
        origin=EntityOrigin.AI,
    )
    await session.commit()
    return read_row(VisualReferenceRead, row)
