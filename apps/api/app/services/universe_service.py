import re
import unicodedata
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.principal import Principal
from app.authz.service import WorkspaceAccess
from app.core.errors import ConflictError, NotFoundError
from app.models.architect import (
    AISuggestion,
    EntityRelationship,
    UniverseEntity,
    UniverseSettings,
)
from app.models.enums import AISuggestionStatus, UniverseRole, UniverseStatus
from app.models.universe import Universe, UniverseMembership
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.architect import (
    UniverseDetail,
    UniverseSettingsRead,
    UniverseSettingsWrite,
    UniverseUpdate,
)
from app.schemas.universe import CreatorRead, UniverseCreate, UniverseRead
from app.services.audit_service import record_event


def _slugify(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")[:170].rstrip("-")
    return slug or "universe"


def _read(universe: Universe, creator: User | None) -> UniverseRead:
    return UniverseRead(
        id=universe.id,
        workspace_id=universe.workspace_id,
        organization_id=universe.organization_id,
        name=universe.name,
        slug=universe.slug,
        description=universe.description,
        tagline=universe.tagline,
        genre=universe.genre,
        custom_genre=universe.custom_genre,
        universe_type=universe.universe_type,
        primary_language=universe.primary_language,
        status=universe.status,
        created_by=(
            CreatorRead(id=creator.id, display_name=creator.display_name)
            if creator is not None
            else None
        ),
        created_at=universe.created_at,
        updated_at=universe.updated_at,
    )


def _settings_read(settings: UniverseSettings) -> UniverseSettingsRead:
    return UniverseSettingsRead(
        core_concept=settings.core_concept,
        subgenres=settings.subgenres,
        narrative_tone=settings.narrative_tone,
        intended_audience=settings.intended_audience,
        inspiration_notes=settings.inspiration_notes,
        world_configuration=settings.world_configuration,
        world_configuration_notes=settings.world_configuration_notes,
        differentiator=settings.differentiator,
        central_conflict=settings.central_conflict,
        world_uniqueness=settings.world_uniqueness,
        defining_rules=settings.defining_rules,
        audience_emotion=settings.audience_emotion,
        calendar_name=settings.calendar_name,
        time_unit_label=settings.time_unit_label,
        epoch_label=settings.epoch_label,
        version=settings.version,
        updated_at=settings.updated_at,
    )


async def ensure_universe_settings(
    session: AsyncSession, universe: Universe
) -> UniverseSettings:
    settings = await session.get(UniverseSettings, universe.id)
    if settings is None:
        settings = UniverseSettings(
            universe_id=universe.id,
            organization_id=universe.organization_id,
            version=1,
        )
        session.add(settings)
        await session.flush()
    return settings


async def create_universe(
    session: AsyncSession,
    principal: Principal,
    access: WorkspaceAccess,
    payload: UniverseCreate,
) -> UniverseRead:
    await session.scalar(
        select(Workspace)
        .where(Workspace.id == access.workspace.id)
        .with_for_update(key_share=True)
    )
    duplicate = await session.scalar(
        select(Universe.id).where(
            Universe.workspace_id == access.workspace.id,
            func.lower(Universe.name) == func.lower(payload.name),
        )
    )
    if duplicate is not None:
        raise ConflictError(
            "universe_name_taken", "A universe with this name already exists"
        )

    base_slug = _slugify(payload.name)
    slug = base_slug
    suffix = 2
    while await session.scalar(
        select(Universe.id).where(
            Universe.workspace_id == access.workspace.id,
            Universe.slug == slug,
        )
    ):
        slug = f"{base_slug}-{suffix}"
        suffix += 1

    universe = Universe(
        organization_id=access.organization_id,
        workspace_id=access.workspace.id,
        created_by_user_id=principal.user_id,
        name=payload.name,
        slug=slug,
        description=payload.description,
        tagline=payload.tagline,
        genre=payload.genre,
        custom_genre=payload.custom_genre,
        universe_type=payload.universe_type,
        primary_language=payload.primary_language,
        status=UniverseStatus.DRAFT,
    )
    session.add(universe)
    await session.flush()

    settings_data = (
        UniverseSettingsWrite.model_validate(payload.settings)
        if payload.settings is not None
        else UniverseSettingsWrite()
    )
    settings_row = UniverseSettings(
        universe_id=universe.id,
        organization_id=access.organization_id,
        core_concept=settings_data.core_concept,
        subgenres=settings_data.subgenres,
        narrative_tone=settings_data.narrative_tone,
        intended_audience=settings_data.intended_audience,
        inspiration_notes=settings_data.inspiration_notes,
        world_configuration=settings_data.world_configuration,
        world_configuration_notes=settings_data.world_configuration_notes,
        differentiator=settings_data.differentiator,
        central_conflict=settings_data.central_conflict,
        world_uniqueness=settings_data.world_uniqueness,
        defining_rules=settings_data.defining_rules,
        audience_emotion=settings_data.audience_emotion,
        calendar_name=settings_data.calendar_name or "Standard reckoning",
        time_unit_label=settings_data.time_unit_label or "year",
        epoch_label=settings_data.epoch_label,
        version=1,
    )
    session.add(settings_row)
    session.add(
        UniverseMembership(
            universe_id=universe.id,
            user_id=principal.user_id,
            role=UniverseRole.OWNER,
        )
    )
    record_event(
        session,
        organization_id=access.organization_id,
        workspace_id=access.workspace.id,
        actor_user_id=principal.user_id,
        action="universe.created",
        target_type="universe",
        target_id=universe.id,
        metadata={"name": universe.name},
    )
    await session.commit()
    creator = await session.get(User, principal.user_id)
    return _read(universe, creator)


async def list_universes(
    session: AsyncSession,
    workspace_id: UUID,
    limit: int,
    offset: int,
) -> tuple[list[UniverseRead], int]:
    total = await session.scalar(
        select(func.count())
        .select_from(Universe)
        .where(Universe.workspace_id == workspace_id)
    )
    result = await session.execute(
        select(Universe, User)
        .outerjoin(User, User.id == Universe.created_by_user_id)
        .where(Universe.workspace_id == workspace_id)
        .order_by(Universe.created_at.desc(), Universe.id.desc())
        .limit(limit)
        .offset(offset)
    )
    items = [_read(universe, creator) for universe, creator in result]
    return items, total or 0


async def get_universe(
    session: AsyncSession,
    workspace_id: UUID,
    universe_id: UUID,
) -> UniverseRead:
    result = await session.execute(
        select(Universe, User)
        .outerjoin(User, User.id == Universe.created_by_user_id)
        .where(Universe.workspace_id == workspace_id, Universe.id == universe_id)
    )
    row = result.one_or_none()
    if row is None:
        raise NotFoundError("universe_not_found", "Universe not found")
    universe, creator = row
    return _read(universe, creator)


async def get_universe_detail(
    session: AsyncSession,
    universe: Universe,
) -> UniverseDetail:
    settings = await ensure_universe_settings(session, universe)
    await session.commit()
    await session.refresh(settings)

    counts_rows = await session.execute(
        select(UniverseEntity.entity_type, func.count())
        .where(
            UniverseEntity.universe_id == universe.id,
            UniverseEntity.deleted_at.is_(None),
        )
        .group_by(UniverseEntity.entity_type)
    )
    entity_counts = {entity_type.value: count for entity_type, count in counts_rows}
    relationship_count = (
        await session.scalar(
            select(func.count())
            .select_from(EntityRelationship)
            .where(
                EntityRelationship.universe_id == universe.id,
                EntityRelationship.deleted_at.is_(None),
            )
        )
        or 0
    )
    pending_suggestion_count = (
        await session.scalar(
            select(func.count())
            .select_from(AISuggestion)
            .where(
                AISuggestion.universe_id == universe.id,
                AISuggestion.status == AISuggestionStatus.PENDING,
            )
        )
        or 0
    )
    return UniverseDetail(
        id=universe.id,
        workspace_id=universe.workspace_id,
        organization_id=universe.organization_id,
        name=universe.name,
        slug=universe.slug,
        description=universe.description,
        tagline=universe.tagline,
        genre=universe.genre,
        custom_genre=universe.custom_genre,
        universe_type=universe.universe_type,
        primary_language=universe.primary_language,
        status=universe.status,
        created_at=universe.created_at,
        updated_at=universe.updated_at,
        settings=_settings_read(settings),
        entity_counts=entity_counts,
        relationship_count=relationship_count,
        pending_suggestion_count=pending_suggestion_count,
    )


async def update_universe(
    session: AsyncSession,
    *,
    universe: Universe,
    payload: UniverseUpdate,
    actor_user_id: UUID | None,
) -> UniverseDetail:
    locked = await session.scalar(
        select(Universe).where(Universe.id == universe.id).with_for_update()
    )
    assert locked is not None
    if payload.name is not None and payload.name.lower() != locked.name.lower():
        duplicate = await session.scalar(
            select(Universe.id).where(
                Universe.workspace_id == locked.workspace_id,
                Universe.id != locked.id,
                func.lower(Universe.name) == func.lower(payload.name),
            )
        )
        if duplicate is not None:
            raise ConflictError(
                "universe_name_taken", "A universe with this name already exists"
            )
        locked.name = payload.name

    fields = payload.model_fields_set
    for attr in (
        "description",
        "tagline",
        "genre",
        "custom_genre",
        "universe_type",
        "primary_language",
        "status",
    ):
        if attr in fields:
            setattr(locked, attr, getattr(payload, attr))

    record_event(
        session,
        organization_id=locked.organization_id,
        workspace_id=locked.workspace_id,
        actor_user_id=actor_user_id,
        action="universe.updated",
        target_type="universe",
        target_id=locked.id,
        metadata={"universe_id": str(locked.id), "universe_name": locked.name},
    )
    await session.commit()
    await session.refresh(locked)
    return await get_universe_detail(session, locked)


SETTINGS_FIELDS = (
    "core_concept",
    "subgenres",
    "narrative_tone",
    "intended_audience",
    "inspiration_notes",
    "world_configuration",
    "world_configuration_notes",
    "differentiator",
    "central_conflict",
    "world_uniqueness",
    "defining_rules",
    "audience_emotion",
    "calendar_name",
    "time_unit_label",
    "epoch_label",
)


async def update_universe_settings(
    session: AsyncSession,
    *,
    universe: Universe,
    payload: UniverseSettingsWrite,
    actor_user_id: UUID | None,
    commit: bool = True,
) -> UniverseSettingsRead:
    settings = await session.scalar(
        select(UniverseSettings)
        .where(UniverseSettings.universe_id == universe.id)
        .with_for_update()
    )
    if settings is None:
        settings = await ensure_universe_settings(session, universe)
    if (
        payload.expected_version is not None
        and settings.version != payload.expected_version
    ):
        raise ConflictError(
            "version_conflict",
            f"Settings are at version {settings.version}; reload and retry",
        )
    fields = payload.model_fields_set
    for attr in SETTINGS_FIELDS:
        if attr in fields:
            value = getattr(payload, attr)
            if attr in ("calendar_name", "time_unit_label") and not value:
                value = "Standard reckoning" if attr == "calendar_name" else "year"
            setattr(settings, attr, value)
    settings.version += 1
    record_event(
        session,
        organization_id=universe.organization_id,
        workspace_id=universe.workspace_id,
        actor_user_id=actor_user_id,
        action="universe.settings_updated",
        target_type="universe",
        target_id=universe.id,
        metadata={"universe_id": str(universe.id), "universe_name": universe.name},
    )
    if commit:
        await session.commit()
        await session.refresh(settings)
    else:
        await session.flush()
    return _settings_read(settings)
