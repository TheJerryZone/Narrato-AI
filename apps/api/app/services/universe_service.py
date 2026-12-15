import re
import unicodedata
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.principal import Principal
from app.authz.service import WorkspaceAccess
from app.core.errors import ConflictError, NotFoundError
from app.models.enums import UniverseRole, UniverseStatus
from app.models.universe import Universe, UniverseMembership
from app.models.user import User
from app.models.workspace import Workspace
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
        genre=universe.genre,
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
        genre=payload.genre,
        universe_type=payload.universe_type,
        primary_language=payload.primary_language,
        status=UniverseStatus.DRAFT,
    )
    session.add(universe)
    await session.flush()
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
