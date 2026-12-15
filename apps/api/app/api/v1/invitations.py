from datetime import UTC, datetime, timedelta
from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal, require_session
from app.auth.principal import Principal
from app.auth.rate_limit import RateLimiter, rate_limit_key
from app.auth.tokens import hash_token, new_token
from app.authz.catalog import PermissionKey
from app.authz.service import can_manage, load_organization_access, require
from app.core.errors import AppError, ConflictError, NotFoundError
from app.db.session import get_db_session
from app.email.sender import EmailSender
from app.email.templates import as_message, deliver, invitation_template
from app.models.enums import InvitationStatus
from app.models.identity import UserSession
from app.models.invitation import Invitation
from app.models.organization import Organization, OrganizationMembership
from app.models.rbac import Role
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.auth import TokenRequest
from app.schemas.common import API_ERROR_RESPONSES
from app.schemas.invitations import (
    InvitationAcceptResponse,
    InvitationCreate,
    InvitationCreateResponse,
    InvitationPreview,
    InvitationRead,
    InvitationStatusRead,
)
from app.services.audit_service import record_event
from app.services.organization_service import add_member_to_default_workspace

router = APIRouter(tags=["invitations"], responses=API_ERROR_RESPONSES)


def _invitation_status(invitation: Invitation, now: datetime) -> str:
    if invitation.status == InvitationStatus.PENDING and invitation.expires_at < now:
        return "expired"
    return invitation.status.value


async def _invitation_read(
    session: AsyncSession,
    invitation: Invitation,
) -> InvitationRead:
    role = await session.get(Role, invitation.role_key)
    inviter = (
        await session.get(User, invitation.invited_by_user_id)
        if invitation.invited_by_user_id is not None
        else None
    )
    return InvitationRead(
        id=invitation.id,
        email=invitation.email,
        role=invitation.role_key,
        role_name=role.name if role is not None else invitation.role_key,
        status=cast(
            InvitationStatusRead,
            _invitation_status(invitation, datetime.now(UTC)),
        ),
        invited_by_name=inviter.display_name if inviter is not None else None,
        expires_at=invitation.expires_at,
        last_sent_at=invitation.last_sent_at,
        send_count=invitation.send_count,
        created_at=invitation.created_at,
    )


async def _load_invitation(
    session: AsyncSession,
    raw_token: str,
    *,
    lock: bool = False,
) -> Invitation:
    statement = select(Invitation).where(Invitation.token_hash == hash_token(raw_token))
    if lock:
        statement = statement.with_for_update()
    invitation = await session.scalar(statement)
    if invitation is None or invitation.status in {
        InvitationStatus.REVOKED,
        InvitationStatus.DECLINED,
    }:
        raise NotFoundError("invitation_not_found", "Invitation not found")
    if invitation.status == InvitationStatus.ACCEPTED:
        raise ConflictError(
            "invitation_already_accepted", "Invitation has already been accepted"
        )
    if invitation.expires_at < datetime.now(UTC):
        raise AppError("invitation_expired", "Invitation has expired", 410)
    return invitation


async def _invitation_email(
    request: Request,
    session: AsyncSession,
    invitation: Invitation,
    *,
    raw_token: str,
) -> str:
    organization = await session.get(Organization, invitation.organization_id)
    role = await session.get(Role, invitation.role_key)
    inviter = (
        await session.get(User, invitation.invited_by_user_id)
        if invitation.invited_by_user_id is not None
        else None
    )
    if organization is None or role is None:
        raise NotFoundError("organization_not_found", "Organization not found")
    template = invitation_template(
        organization.name,
        role.name,
        inviter.display_name if inviter is not None else "A Narrato member",
        raw_token,
        request.app.state.settings.web_app_url,
    )
    return await deliver(
        cast(EmailSender, request.app.state.email_sender),
        as_message(invitation.email, template),
        user_id=str(invitation.invited_by_user_id or invitation.id),
        kind="invitation",
    )


@router.get(
    "/organizations/{organization_id}/invitations",
    response_model=list[InvitationRead],
)
async def list_invitations(
    organization_id: UUID,
    status: Literal["pending", "accepted", "declined", "revoked", "expired"]
    | None = None,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[InvitationRead]:
    access = await load_organization_access(session, principal, organization_id)
    require(access, PermissionKey.MEMBERS_INVITE)
    now = datetime.now(UTC)
    statement = select(Invitation).where(Invitation.organization_id == organization_id)
    if status == "expired":
        statement = statement.where(
            Invitation.status == InvitationStatus.PENDING,
            Invitation.expires_at < now,
        )
    elif status == "pending":
        statement = statement.where(
            Invitation.status == InvitationStatus.PENDING,
            Invitation.expires_at >= now,
        )
    elif status is not None:
        statement = statement.where(Invitation.status == status)
    invitations = (
        await session.scalars(
            statement.order_by(Invitation.created_at.desc(), Invitation.id)
        )
    ).all()
    return [await _invitation_read(session, item) for item in invitations]


@router.post(
    "/organizations/{organization_id}/invitations",
    response_model=InvitationCreateResponse,
    status_code=201,
)
async def create_invitation(
    organization_id: UUID,
    payload: InvitationCreate,
    request: Request,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> InvitationCreateResponse:
    access = await load_organization_access(session, principal, organization_id)
    require(access, PermissionKey.MEMBERS_INVITE)
    if not principal.email_verified:
        raise AppError(
            "email_not_verified", "Verify your email before inviting members", 403
        )
    role = await session.get(Role, payload.role)
    if role is None:
        raise AppError("validation_error", "Role is not recognized", 422)
    can_manage(access, 0, role.rank, PermissionKey.MEMBERS_INVITE)
    await session.scalar(
        select(Organization.id)
        .where(Organization.id == organization_id)
        .with_for_update(key_share=True)
    )
    member_id = await session.scalar(
        select(OrganizationMembership.id)
        .join(User, User.id == OrganizationMembership.user_id)
        .where(
            OrganizationMembership.organization_id == organization_id,
            func.lower(User.email) == payload.email,
        )
    )
    if member_id is not None:
        raise ConflictError("already_member", "This user is already a member")
    existing = await session.scalar(
        select(Invitation.id).where(
            Invitation.organization_id == organization_id,
            Invitation.email == payload.email,
            Invitation.status == InvitationStatus.PENDING,
        )
    )
    if existing is not None:
        raise ConflictError("invitation_pending", "A pending invitation already exists")
    limiter: RateLimiter = request.app.state.rate_limiter
    raw_token = new_token()
    now = datetime.now(UTC)
    invitation = Invitation(
        organization_id=organization_id,
        email=payload.email,
        role_key=role.key,
        token_hash=hash_token(raw_token),
        status=InvitationStatus.PENDING,
        invited_by_user_id=principal.user_id,
        expires_at=now + timedelta(days=7),
        last_sent_at=now,
        send_count=1,
    )
    session.add(invitation)
    await session.flush()
    limiter_result = await limiter.hit(
        rate_limit_key("invitation-send", str(invitation.id)), 5, 86400
    )
    if not limiter_result.allowed:
        raise AppError(
            "too_many_attempts",
            "Invitation send limit reached",
            429,
            headers={"Retry-After": str(limiter_result.retry_after_s)},
        )
    record_event(
        session,
        organization_id=organization_id,
        workspace_id=None,
        actor_user_id=principal.user_id,
        action="member.invited",
        target_type="invitation",
        target_id=invitation.id,
        metadata={
            "email": payload.email,
            "role": role.key,
            "role_name": role.name,
        },
    )
    await session.commit()
    delivery = await _invitation_email(
        request, session, invitation, raw_token=raw_token
    )
    return InvitationCreateResponse(
        invitation=await _invitation_read(session, invitation),
        delivery=delivery,
    )


@router.post(
    "/organizations/{organization_id}/invitations/{invitation_id}/resend",
    response_model=InvitationCreateResponse,
)
async def resend_invitation(
    organization_id: UUID,
    invitation_id: UUID,
    request: Request,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> InvitationCreateResponse:
    access = await load_organization_access(session, principal, organization_id)
    require(access, PermissionKey.MEMBERS_INVITE)
    invitation = await session.scalar(
        select(Invitation)
        .where(
            Invitation.id == invitation_id,
            Invitation.organization_id == organization_id,
        )
        .with_for_update()
    )
    if invitation is None:
        raise NotFoundError("invitation_not_found", "Invitation not found")
    if invitation.status != InvitationStatus.PENDING:
        raise ConflictError("invitation_not_pending", "Invitation is not pending")
    role = await session.get(Role, invitation.role_key)
    if role is None:
        raise NotFoundError("role_not_found", "Role not found")
    can_manage(access, 0, role.rank, PermissionKey.MEMBERS_INVITE)
    limiter: RateLimiter = request.app.state.rate_limiter
    result = await limiter.hit(
        rate_limit_key("invitation-send", str(invitation.id)), 5, 86400
    )
    if not result.allowed:
        raise AppError(
            "too_many_attempts",
            "Invitation send limit reached",
            429,
            headers={"Retry-After": str(result.retry_after_s)},
        )
    raw_token = new_token()
    now = datetime.now(UTC)
    invitation.token_hash = hash_token(raw_token)
    invitation.expires_at = now + timedelta(days=7)
    invitation.last_sent_at = now
    invitation.send_count += 1
    await session.commit()
    delivery = await _invitation_email(
        request, session, invitation, raw_token=raw_token
    )
    return InvitationCreateResponse(
        invitation=await _invitation_read(session, invitation),
        delivery=delivery,
    )


@router.delete(
    "/organizations/{organization_id}/invitations/{invitation_id}",
    status_code=204,
    response_model=None,
)
async def revoke_invitation(
    organization_id: UUID,
    invitation_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    access = await load_organization_access(session, principal, organization_id)
    require(access, PermissionKey.MEMBERS_INVITE)
    invitation = await session.scalar(
        select(Invitation)
        .where(
            Invitation.id == invitation_id,
            Invitation.organization_id == organization_id,
        )
        .with_for_update()
    )
    if invitation is None:
        raise NotFoundError("invitation_not_found", "Invitation not found")
    if invitation.status != InvitationStatus.PENDING:
        raise ConflictError("invitation_not_pending", "Invitation is not pending")
    role = await session.get(Role, invitation.role_key)
    if role is None:
        raise NotFoundError("role_not_found", "Role not found")
    can_manage(access, 0, role.rank, PermissionKey.MEMBERS_INVITE)
    invitation.status = InvitationStatus.REVOKED
    record_event(
        session,
        organization_id=organization_id,
        workspace_id=None,
        actor_user_id=principal.user_id,
        action="invitation.revoked",
        target_type="invitation",
        target_id=invitation.id,
        metadata={"email": invitation.email},
    )
    await session.commit()
    return Response(status_code=204)


@router.get("/invitations/lookup", response_model=InvitationPreview)
async def lookup_invitation(
    token: str,
    session: AsyncSession = Depends(get_db_session),
) -> InvitationPreview:
    invitation = await _load_invitation(session, token)
    organization = await session.get(Organization, invitation.organization_id)
    role = await session.get(Role, invitation.role_key)
    inviter = (
        await session.get(User, invitation.invited_by_user_id)
        if invitation.invited_by_user_id is not None
        else None
    )
    if organization is None or role is None:
        raise NotFoundError("invitation_not_found", "Invitation not found")
    return InvitationPreview(
        organization_name=organization.name,
        organization_type=organization.organization_type.value,
        role=role.key,
        role_name=role.name,
        email=invitation.email,
        invited_by_name=inviter.display_name if inviter is not None else None,
        expires_at=invitation.expires_at,
    )


@router.post("/invitations/accept", response_model=InvitationAcceptResponse)
async def accept_invitation(
    payload: TokenRequest,
    principal: Principal = Depends(require_session),
    session: AsyncSession = Depends(get_db_session),
) -> InvitationAcceptResponse:
    if not principal.email_verified:
        raise AppError(
            "email_not_verified", "Verify your email before accepting invitations", 403
        )
    invitation = await _load_invitation(session, payload.token, lock=True)
    if invitation.email != principal.email.lower():
        raise AppError(
            "invitation_email_mismatch",
            "Invitation email does not match the account email",
            403,
        )
    role = await session.get(Role, invitation.role_key)
    if role is None:
        raise NotFoundError("role_not_found", "Invitation role not found")
    organization_id = invitation.organization_id
    membership_id = await session.scalar(
        select(OrganizationMembership.id).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == principal.user_id,
        )
    )
    workspace = await session.scalar(
        select(Workspace).where(
            Workspace.organization_id == organization_id,
            Workspace.is_default.is_(True),
        )
    )
    if workspace is None:
        raise NotFoundError("workspace_not_found", "Default workspace not found")
    if membership_id is None:
        await add_member_to_default_workspace(
            session,
            organization_id=organization_id,
            user_id=principal.user_id,
            role=invitation.role_key,
        )
    invitation.status = InvitationStatus.ACCEPTED
    invitation.responded_at = datetime.now(UTC)
    invitation.responded_by_user_id = principal.user_id
    user_session = await session.get(UserSession, principal.session_id)
    if user_session is None:
        raise AppError("authentication_required", "Authentication is required", 401)
    user_session.active_organization_id = organization_id
    record_event(
        session,
        organization_id=organization_id,
        workspace_id=workspace.id,
        actor_user_id=principal.user_id,
        action="invitation.accepted",
        target_type="invitation",
        target_id=invitation.id,
        metadata={"role": role.key, "role_name": role.name},
    )
    await session.commit()
    return InvitationAcceptResponse(organization_id=organization_id)


@router.post("/invitations/decline", status_code=204, response_model=None)
async def decline_invitation(
    payload: TokenRequest,
    principal: Principal = Depends(require_session),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    invitation = await _load_invitation(session, payload.token, lock=True)
    if invitation.email != principal.email.lower():
        raise AppError(
            "invitation_email_mismatch",
            "Invitation email does not match the account email",
            403,
        )
    invitation.status = InvitationStatus.DECLINED
    invitation.responded_at = datetime.now(UTC)
    invitation.responded_by_user_id = principal.user_id
    workspace = await session.scalar(
        select(Workspace).where(
            Workspace.organization_id == invitation.organization_id,
            Workspace.is_default.is_(True),
        )
    )
    record_event(
        session,
        organization_id=invitation.organization_id,
        workspace_id=workspace.id if workspace is not None else None,
        actor_user_id=principal.user_id,
        action="invitation.declined",
        target_type="invitation",
        target_id=invitation.id,
        metadata={},
    )
    await session.commit()
    return Response(status_code=204)
