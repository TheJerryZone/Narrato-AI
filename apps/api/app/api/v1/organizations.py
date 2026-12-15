from datetime import UTC, datetime
from uuid import UUID

import anyio
from fastapi import APIRouter, Depends, File, Request, Response, UploadFile
from fastapi.responses import Response as BinaryResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal, require_session
from app.auth.principal import Principal
from app.authz.catalog import PermissionKey
from app.authz.service import load_organization_access, require
from app.core.errors import AppError, NotFoundError
from app.db.session import get_db_session
from app.models.audit import AuditEvent
from app.models.enums import InvitationStatus
from app.models.identity import UserSession
from app.models.invitation import Invitation
from app.models.organization import Organization, OrganizationMembership
from app.models.user import User
from app.schemas.activity import ActivityActor, ActivityItem, ActivityResponse
from app.schemas.common import API_ERROR_RESPONSES
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationRead,
    OrganizationSummary,
    OrganizationUpdate,
)
from app.services.audit_service import record_event
from app.services.identity_service import list_organization_summaries
from app.services.organization_service import create_organization
from app.storage.base import AssetStorage

router = APIRouter(
    prefix="/organizations",
    tags=["organizations"],
    responses=API_ERROR_RESPONSES,
)
_MAX_LOGO_BYTES = 1_048_576


async def _organization_read(
    session: AsyncSession,
    organization: Organization,
    role_key: str,
    permissions: frozenset[str],
) -> OrganizationRead:
    member_count = await session.scalar(
        select(func.count(OrganizationMembership.id)).where(
            OrganizationMembership.organization_id == organization.id
        )
    )
    pending_invitation_count: int | None = None
    if PermissionKey.MEMBERS_INVITE.value in permissions:
        pending_invitation_count = await session.scalar(
            select(func.count())
            .select_from(Invitation)
            .where(
                Invitation.organization_id == organization.id,
                Invitation.status == InvitationStatus.PENDING,
                Invitation.expires_at >= datetime.now(UTC),
            )
        )
    return OrganizationRead(
        id=organization.id,
        name=organization.name,
        slug=organization.slug,
        organization_type=organization.organization_type,
        description=organization.description,
        industry=organization.industry,
        size=organization.size,
        website=organization.website,
        country=organization.country,
        preferred_language=organization.preferred_language,
        timezone=organization.timezone,
        has_logo=organization.logo_key is not None,
        created_at=organization.created_at,
        updated_at=organization.updated_at,
        member_count=int(member_count or 0),
        pending_invitation_count=(
            int(pending_invitation_count)
            if pending_invitation_count is not None
            else None
        ),
        role=role_key,
        permissions=sorted(permissions),
    )


@router.get("", response_model=list[OrganizationSummary])
async def list_organizations(
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[OrganizationSummary]:
    summaries, _ = await list_organization_summaries(session, principal)
    return summaries


@router.post("", response_model=OrganizationRead, status_code=201)
async def create_organization_route(
    payload: OrganizationCreate,
    principal: Principal = Depends(require_session),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationRead:
    user = await session.get(User, principal.user_id)
    user_session = await session.get(UserSession, principal.session_id)
    if user is None or user_session is None:
        raise NotFoundError("user_not_found", "User not found")
    organization = await create_organization(
        session,
        owner=user,
        **payload.model_dump(),
    )
    user_session.active_organization_id = organization.id
    await session.flush()
    access = await load_organization_access(session, principal, organization.id)
    response = await _organization_read(
        session, organization, access.role_key, access.permissions
    )
    await session.commit()
    return response


@router.get("/{organization_id}", response_model=OrganizationRead)
async def read_organization(
    organization_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationRead:
    access = await load_organization_access(session, principal, organization_id)
    require(access, PermissionKey.ORGANIZATION_READ)
    return await _organization_read(
        session, access.organization, access.role_key, access.permissions
    )


@router.patch("/{organization_id}", response_model=OrganizationRead)
async def update_organization(
    organization_id: UUID,
    payload: OrganizationUpdate,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationRead:
    access = await load_organization_access(session, principal, organization_id)
    require(access, PermissionKey.ORGANIZATION_UPDATE)
    changed_fields: list[str] = []
    for field_name, value in payload.model_dump(exclude_unset=True).items():
        if getattr(access.organization, field_name) != value:
            setattr(access.organization, field_name, value)
            changed_fields.append(field_name)
    if changed_fields:
        record_event(
            session,
            organization_id=organization_id,
            workspace_id=None,
            actor_user_id=principal.user_id,
            action="organization.updated",
            target_type="organization",
            target_id=organization_id,
            metadata={"changed_fields": sorted(changed_fields)},
        )
    await session.flush()
    await session.refresh(access.organization)
    response = await _organization_read(
        session, access.organization, access.role_key, access.permissions
    )
    await session.commit()
    return response


def _logo_media_type(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    return None


@router.put("/{organization_id}/logo", status_code=204, response_model=None)
async def upload_logo(
    organization_id: UUID,
    request: Request,
    file: UploadFile = File(...),
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    access = await load_organization_access(session, principal, organization_id)
    require(access, PermissionKey.ORGANIZATION_UPDATE)
    data = await file.read(_MAX_LOGO_BYTES + 1)
    if len(data) > _MAX_LOGO_BYTES:
        raise AppError("file_too_large", "Logo file must be at most 1 MiB", 413)
    media_type = _logo_media_type(data)
    if media_type is None:
        raise AppError(
            "unsupported_media_type",
            "Logo must be a PNG, JPEG, or WebP image",
            415,
        )
    storage: AssetStorage = request.app.state.storage
    key = f"organizations/{organization_id}/logo"
    await anyio.to_thread.run_sync(storage.put, key, data, media_type)
    access.organization.logo_key = key
    access.organization.logo_content_type = media_type
    record_event(
        session,
        organization_id=organization_id,
        workspace_id=None,
        actor_user_id=principal.user_id,
        action="organization.logo_updated",
        target_type="organization",
        target_id=organization_id,
        metadata={"content_type": media_type},
    )
    await session.commit()
    return Response(status_code=204)


@router.delete("/{organization_id}/logo", status_code=204, response_model=None)
async def delete_logo(
    organization_id: UUID,
    request: Request,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    access = await load_organization_access(session, principal, organization_id)
    require(access, PermissionKey.ORGANIZATION_UPDATE)
    if access.organization.logo_key is not None:
        storage: AssetStorage = request.app.state.storage
        await anyio.to_thread.run_sync(storage.delete, access.organization.logo_key)
        access.organization.logo_key = None
        access.organization.logo_content_type = None
        record_event(
            session,
            organization_id=organization_id,
            workspace_id=None,
            actor_user_id=principal.user_id,
            action="organization.logo_removed",
            target_type="organization",
            target_id=organization_id,
            metadata={},
        )
        await session.commit()
    return Response(status_code=204)


@router.get("/{organization_id}/logo", response_model=None)
async def get_logo(
    organization_id: UUID,
    request: Request,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    access = await load_organization_access(session, principal, organization_id)
    require(access, PermissionKey.ORGANIZATION_READ)
    if (
        access.organization.logo_key is None
        or access.organization.logo_content_type is None
    ):
        raise NotFoundError("logo_not_found", "Organization logo not found")
    storage: AssetStorage = request.app.state.storage
    try:
        data = await anyio.to_thread.run_sync(storage.get, access.organization.logo_key)
    except FileNotFoundError as exc:
        raise NotFoundError("logo_not_found", "Organization logo not found") from exc
    return BinaryResponse(
        content=data,
        media_type=access.organization.logo_content_type,
        headers={
            "Cache-Control": "private, max-age=300",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{organization_id}/activity", response_model=ActivityResponse)
async def organization_activity(
    organization_id: UUID,
    limit: int = 20,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ActivityResponse:
    if limit < 1 or limit > 50:
        raise AppError("validation_error", "limit must be between 1 and 50", 422)
    access = await load_organization_access(session, principal, organization_id)
    require(access, PermissionKey.AUDIT_READ)
    result = await session.execute(
        select(AuditEvent, User)
        .outerjoin(User, User.id == AuditEvent.actor_user_id)
        .where(AuditEvent.organization_id == organization_id)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .limit(limit)
    )
    return ActivityResponse(
        items=[
            ActivityItem(
                id=event.id,
                action=event.action,
                target_type=event.target_type,
                target_id=event.target_id,
                actor=(
                    ActivityActor(id=actor.id, display_name=actor.display_name)
                    if actor is not None
                    else None
                ),
                metadata=event.event_metadata,
                created_at=event.created_at,
            )
            for event, actor in result
        ]
    )
