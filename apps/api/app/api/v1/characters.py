"""Character Intelligence API: dossiers, records, relationships, variants, reviews."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal
from app.auth.principal import Principal
from app.authz.catalog import PermissionKey
from app.authz.service import UniverseAccess, resolve_universe_access
from app.characters import schemas as s
from app.characters import service
from app.core.errors import NotFoundError
from app.db.session import get_db_session
from app.models.character import (
    CharacterAbility,
    CharacterArc,
    CharacterDialogueSample,
    CharacterGoal,
    CharacterMemory,
    CharacterRelationshipEvent,
    CharacterState,
    CharacterVersion,
    CharacterVisualReference,
)
from app.schemas.common import API_ERROR_RESPONSES

router = APIRouter(
    prefix="/universes/{universe_id}",
    tags=["characters"],
    responses=API_ERROR_RESPONSES,
)

READ = PermissionKey.UNIVERSES_READ
CREATE = PermissionKey.CONTENT_CREATE
EDIT = PermissionKey.CONTENT_EDIT
APPROVE = PermissionKey.CONTENT_APPROVE
UPLOAD = PermissionKey.ASSETS_UPLOAD


class Scope:
    def __init__(
        self, access: UniverseAccess, principal: Principal, session: AsyncSession
    ) -> None:
        self.universe = access.universe
        self.user_id = principal.user_id
        self.session = session
        self.can_approve = APPROVE.value in access.workspace_access.permissions


def scoped(permission: PermissionKey) -> Callable[..., Any]:
    async def dependency(
        universe_id: UUID,
        principal: Principal = Depends(get_principal),
        session: AsyncSession = Depends(get_db_session),
    ) -> Scope:
        access = await resolve_universe_access(
            session, principal, universe_id, permission
        )
        return Scope(access, principal, session)

    return dependency


@router.get("/characters", response_model=list[s.CharacterCard])
async def read_characters(
    scope: Scope = Depends(scoped(READ)),
) -> list[s.CharacterCard]:
    return await service.list_characters(scope.session, scope.universe.id)


@router.post(
    "/characters",
    response_model=s.CharacterDossier,
    status_code=status.HTTP_201_CREATED,
)
async def post_character(
    payload: s.CharacterCreate, scope: Scope = Depends(scoped(CREATE))
) -> s.CharacterDossier:
    character = await service.create_character(
        scope.session,
        universe=scope.universe,
        payload=payload,
        actor_user_id=scope.user_id,
        can_approve=scope.can_approve,
    )
    return await _dossier(scope, character.id)


async def _dossier(scope: Scope, character_id: UUID) -> s.CharacterDossier:
    await scope.session.commit()
    character = await service.get_character(
        scope.session, scope.universe.id, character_id
    )
    await scope.session.refresh(character)
    dossier = await service.get_dossier(scope.session, scope.universe, character)
    await scope.session.commit()
    return dossier


@router.get("/character-relations", response_model=list[s.CharacterRelationRead])
async def read_character_relations(
    scope: Scope = Depends(scoped(READ)),
) -> list[s.CharacterRelationRead]:
    relations, _ = await service.list_relations(scope.session, scope.universe.id)
    return relations


@router.get("/characters/{character_id}", response_model=s.CharacterDossier)
async def read_character(
    character_id: UUID, scope: Scope = Depends(scoped(READ))
) -> s.CharacterDossier:
    return await _dossier(scope, character_id)


@router.patch("/characters/{character_id}/profile", response_model=s.ProfileRead)
async def patch_character_profile(
    character_id: UUID,
    payload: s.ProfileUpdate,
    scope: Scope = Depends(scoped(EDIT)),
) -> s.ProfileRead:
    character = await service.get_character(
        scope.session, scope.universe.id, character_id
    )
    profile = await service.update_profile(
        scope.session,
        universe=scope.universe,
        character=character,
        payload=payload,
        actor_user_id=scope.user_id,
    )
    await scope.session.commit()
    await scope.session.refresh(profile)
    return service.read_row(s.ProfileRead, profile)


@router.get(
    "/characters/{character_id}/versions", response_model=list[s.ProfileVersionRead]
)
async def read_character_versions(
    character_id: UUID, scope: Scope = Depends(scoped(READ))
) -> list[s.ProfileVersionRead]:
    character = await service.get_character(
        scope.session, scope.universe.id, character_id
    )
    rows = await scope.session.scalars(
        select(CharacterVersion)
        .where(CharacterVersion.character_id == character.id)
        .order_by(CharacterVersion.version.desc())
        .limit(100)
    )
    return [service.read_row(s.ProfileVersionRead, row) for row in rows]


@router.post(
    "/characters/{character_id}/versions/{version}/revert",
    response_model=s.ProfileRead,
)
async def post_revert_character(
    character_id: UUID, version: int, scope: Scope = Depends(scoped(EDIT))
) -> s.ProfileRead:
    character = await service.get_character(
        scope.session, scope.universe.id, character_id
    )
    profile = await service.revert_profile(
        scope.session,
        universe=scope.universe,
        character=character,
        version=version,
        actor_user_id=scope.user_id,
    )
    await scope.session.commit()
    await scope.session.refresh(profile)
    return service.read_row(s.ProfileRead, profile)


def _record_routes(
    path: str,
    model: Any,
    write: type[BaseModel],
    update: type[BaseModel],
    read: type[BaseModel],
    create_permission: PermissionKey = CREATE,
    edit_permission: PermissionKey = EDIT,
) -> None:
    base = "/characters/{character_id}/" + path

    async def create(
        character_id: UUID,
        payload: write,  # type: ignore[valid-type]
        scope: Scope = Depends(scoped(create_permission)),
    ) -> Any:
        character = await service.get_character(
            scope.session, scope.universe.id, character_id
        )
        row = await service.create_item(
            scope.session,
            model,
            universe=scope.universe,
            character=character,
            values=payload.model_dump(),  # type: ignore[attr-defined]
            actor_user_id=scope.user_id,
            can_approve=scope.can_approve,
        )
        await scope.session.commit()
        return service.read_row(read, row)

    async def replace(
        character_id: UUID,
        record_id: UUID,
        payload: update,  # type: ignore[valid-type]
        scope: Scope = Depends(scoped(edit_permission)),
    ) -> Any:
        character = await service.get_character(
            scope.session, scope.universe.id, character_id
        )
        row = await service.update_item(
            scope.session,
            model,
            universe=scope.universe,
            character=character,
            item_id=record_id,
            values=payload.model_dump(),  # type: ignore[attr-defined]
            actor_user_id=scope.user_id,
            can_approve=scope.can_approve,
        )
        await scope.session.commit()
        return service.read_row(read, row)

    async def remove(
        character_id: UUID,
        record_id: UUID,
        scope: Scope = Depends(scoped(edit_permission)),
    ) -> None:
        character = await service.get_character(
            scope.session, scope.universe.id, character_id
        )
        await service.delete_item(
            scope.session,
            model,
            universe=scope.universe,
            character=character,
            item_id=record_id,
            actor_user_id=scope.user_id,
        )
        await scope.session.commit()

    slug = path.replace("-", "_")
    router.add_api_route(
        base,
        create,
        methods=["POST"],
        response_model=read,
        status_code=201,
        name=f"create_character_{slug}",
    )
    router.add_api_route(
        base + "/{record_id}",
        replace,
        methods=["PUT"],
        response_model=read,
        name=f"replace_character_{slug}",
    )
    router.add_api_route(
        base + "/{record_id}",
        remove,
        methods=["DELETE"],
        status_code=204,
        name=f"delete_character_{slug}",
    )


_record_routes("memories", CharacterMemory, s.MemoryWrite, s.MemoryUpdate, s.MemoryRead)
_record_routes(
    "abilities", CharacterAbility, s.AbilityWrite, s.AbilityUpdate, s.AbilityRead
)
_record_routes("goals", CharacterGoal, s.GoalWrite, s.GoalUpdate, s.GoalRead)
_record_routes("arcs", CharacterArc, s.ArcWrite, s.ArcUpdate, s.ArcRead)
_record_routes("states", CharacterState, s.StateWrite, s.StateUpdate, s.StateRead)
_record_routes(
    "dialogue-samples",
    CharacterDialogueSample,
    s.DialogueSampleWrite,
    s.DialogueSampleUpdate,
    s.DialogueSampleRead,
)
_record_routes(
    "references",
    CharacterVisualReference,
    s.VisualReferenceWrite,
    s.VisualReferenceUpdate,
    s.VisualReferenceRead,
    UPLOAD,
    UPLOAD,
)


@router.post(
    "/characters/{character_id}/references/{record_id}/approval",
    response_model=s.VisualReferenceRead,
)
async def post_reference_approval(
    character_id: UUID,
    record_id: UUID,
    payload: s.ApprovalWrite,
    scope: Scope = Depends(scoped(APPROVE)),
) -> s.VisualReferenceRead:
    character = await service.get_character(
        scope.session, scope.universe.id, character_id
    )
    row = await service.set_reference_approval(
        scope.session,
        universe=scope.universe,
        character=character,
        reference_id=record_id,
        expected_version=payload.expected_version,
        approved=payload.approved,
        actor_user_id=scope.user_id,
    )
    await scope.session.commit()
    return service.read_row(s.VisualReferenceRead, row)


@router.post(
    "/characters/{character_id}/dialogue-samples/{record_id}/approval",
    response_model=s.DialogueSampleRead,
)
async def post_sample_approval(
    character_id: UUID,
    record_id: UUID,
    payload: s.ApprovalWrite,
    scope: Scope = Depends(scoped(APPROVE)),
) -> s.DialogueSampleRead:
    character = await service.get_character(
        scope.session, scope.universe.id, character_id
    )
    row = await service.set_sample_approval(
        scope.session,
        character=character,
        sample_id=record_id,
        expected_version=payload.expected_version,
        approved=payload.approved,
    )
    await scope.session.commit()
    return service.read_row(s.DialogueSampleRead, row)


@router.post(
    "/characters/{character_id}/variants",
    response_model=s.CharacterDossier,
    status_code=status.HTTP_201_CREATED,
)
async def post_variant(
    character_id: UUID,
    payload: s.VariantCreate,
    scope: Scope = Depends(scoped(CREATE)),
) -> s.CharacterDossier:
    original = await service.get_character(
        scope.session, scope.universe.id, character_id
    )
    variant = await service.create_variant(
        scope.session,
        universe=scope.universe,
        original=original,
        payload=payload,
        actor_user_id=scope.user_id,
        can_approve=scope.can_approve,
    )
    return await _dossier(scope, variant.id)


@router.put(
    "/character-relations/{relationship_id}/perspectives/{character_id}",
    response_model=s.PerspectiveRead,
)
async def put_perspective(
    relationship_id: UUID,
    character_id: UUID,
    payload: s.PerspectiveWrite,
    scope: Scope = Depends(scoped(EDIT)),
) -> s.PerspectiveRead:
    row = await service.write_perspective(
        scope.session,
        universe=scope.universe,
        relationship_id=relationship_id,
        character_id=character_id,
        payload=payload,
        actor_user_id=scope.user_id,
    )
    await scope.session.commit()
    return service.read_row(s.PerspectiveRead, row)


async def _relationship_event(
    scope: Scope, relationship_id: UUID, event_id: UUID
) -> CharacterRelationshipEvent:
    await service.get_character_relationship(
        scope.session, scope.universe.id, relationship_id
    )
    row = await scope.session.scalar(
        select(CharacterRelationshipEvent)
        .where(
            CharacterRelationshipEvent.id == event_id,
            CharacterRelationshipEvent.relationship_id == relationship_id,
            CharacterRelationshipEvent.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if row is None:
        raise NotFoundError("record_not_found", "Record not found")
    return row


@router.post(
    "/character-relations/{relationship_id}/events",
    response_model=s.RelationshipEventRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_relationship_event(
    relationship_id: UUID,
    payload: s.RelationshipEventWrite,
    scope: Scope = Depends(scoped(CREATE)),
) -> s.RelationshipEventRead:
    _, source, _ = await service.get_character_relationship(
        scope.session, scope.universe.id, relationship_id
    )
    row = CharacterRelationshipEvent(
        organization_id=scope.universe.organization_id,
        universe_id=scope.universe.id,
        relationship_id=relationship_id,
        created_by_user_id=scope.user_id,
        **payload.model_dump(),
    )
    scope.session.add(row)
    service.audit(
        scope.session,
        scope.universe,
        scope.user_id,
        "character.relationship_event_added",
        source,
    )
    await scope.session.commit()
    await scope.session.refresh(row)
    return service.read_row(s.RelationshipEventRead, row)


@router.put(
    "/character-relations/{relationship_id}/events/{event_id}",
    response_model=s.RelationshipEventRead,
)
async def put_relationship_event(
    relationship_id: UUID,
    event_id: UUID,
    payload: s.RelationshipEventUpdate,
    scope: Scope = Depends(scoped(EDIT)),
) -> s.RelationshipEventRead:
    row = await _relationship_event(scope, relationship_id, event_id)
    service.check_version(row.version, payload.expected_version)
    for key, value in payload.model_dump(exclude={"expected_version"}).items():
        setattr(row, key, value)
    row.version += 1
    await scope.session.commit()
    await scope.session.refresh(row)
    return service.read_row(s.RelationshipEventRead, row)


@router.delete(
    "/character-relations/{relationship_id}/events/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_relationship_event(
    relationship_id: UUID,
    event_id: UUID,
    scope: Scope = Depends(scoped(EDIT)),
) -> None:
    row = await _relationship_event(scope, relationship_id, event_id)
    row.deleted_at = datetime.now(UTC)
    await scope.session.commit()


@router.get(
    "/characters/{character_id}/consistency-reports",
    response_model=list[s.ReportRead],
)
async def read_consistency_reports(
    character_id: UUID, scope: Scope = Depends(scoped(READ))
) -> list[s.ReportRead]:
    character = await service.get_character(
        scope.session, scope.universe.id, character_id
    )
    return await service.read_reports(scope.session, character.id)


@router.post(
    "/characters/{character_id}/findings/{finding_id}/resolve",
    response_model=s.FindingRead,
)
async def post_resolve_finding(
    character_id: UUID,
    finding_id: UUID,
    payload: s.FindingResolve,
    scope: Scope = Depends(scoped(APPROVE)),
) -> s.FindingRead:
    character = await service.get_character(
        scope.session, scope.universe.id, character_id
    )
    row = await service.resolve_finding(
        scope.session,
        universe=scope.universe,
        character=character,
        finding_id=finding_id,
        payload=payload,
        actor_user_id=scope.user_id,
    )
    await scope.session.commit()
    return service.read_row(s.FindingRead, row)


@router.get("/interactions", response_model=list[s.InteractionRead])
async def read_interactions(
    character_id: UUID | None = None, scope: Scope = Depends(scoped(READ))
) -> list[s.InteractionRead]:
    return await service.list_interactions(
        scope.session, scope.universe.id, character_id
    )


@router.post(
    "/interactions/{interaction_id}/approval", response_model=s.InteractionRead
)
async def post_interaction_approval(
    interaction_id: UUID,
    payload: s.ApprovalWrite,
    scope: Scope = Depends(scoped(APPROVE)),
) -> s.InteractionRead:
    row = await service.lock_interaction(
        scope.session, scope.universe.id, interaction_id
    )
    service.check_version(row.version, payload.expected_version)
    row.approved = payload.approved
    row.version += 1
    await scope.session.commit()
    await scope.session.refresh(row)
    return service.read_row(s.InteractionRead, row)


@router.delete("/interactions/{interaction_id}", status_code=204)
async def delete_interaction(
    interaction_id: UUID, scope: Scope = Depends(scoped(EDIT))
) -> None:
    row = await service.lock_interaction(
        scope.session, scope.universe.id, interaction_id
    )
    row.deleted_at = datetime.now(UTC)
    await scope.session.commit()
