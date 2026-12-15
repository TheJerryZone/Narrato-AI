from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

import anyio
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_session
from app.auth.passwords import (
    hash_password,
    needs_rehash,
    verify_dummy_password,
    verify_password,
)
from app.auth.principal import Principal
from app.auth.rate_limit import RateLimiter, get_client_ip, rate_limit_key
from app.auth.tokens import hash_token, new_token
from app.core.config import Settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.db.session import get_db_session
from app.email.sender import EmailSender
from app.email.templates import (
    as_message,
    deliver,
    password_reset_template,
    verification_template,
)
from app.models.enums import InvitationStatus
from app.models.identity import (
    EmailVerificationToken,
    PasswordResetToken,
    UserSession,
)
from app.models.invitation import Invitation
from app.models.rbac import Role
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.auth import (
    AuthSessionResponse,
    AuthUser,
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RegisterRequest,
    SessionRead,
    TokenRequest,
)
from app.schemas.common import API_ERROR_RESPONSES
from app.services.audit_service import record_event
from app.services.auth_service import create_session, first_organization_id
from app.services.organization_service import (
    add_member_to_default_workspace,
    create_organization,
)

router = APIRouter(prefix="/auth", tags=["auth"], responses=API_ERROR_RESPONSES)


def _user_read(user: User) -> AuthUser:
    return AuthUser(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        email_verified=user.email_verified_at is not None,
    )


def _rate_limited(retry_after_s: int) -> AppError:
    return AppError(
        "too_many_attempts",
        "Too many attempts. Please try again later.",
        429,
        headers={"Retry-After": str(retry_after_s)},
    )


def _new_verification_token(session: AsyncSession, user_id: UUID) -> str:
    token = new_token()
    now = datetime.now(UTC)
    session.add(
        EmailVerificationToken(
            user_id=user_id,
            token_hash=hash_token(token),
            created_at=now,
            expires_at=now + timedelta(hours=24),
        )
    )
    return token


async def _active_invitation(session: AsyncSession, raw_token: str) -> Invitation:
    invitation = await session.scalar(
        select(Invitation)
        .where(Invitation.token_hash == hash_token(raw_token))
        .with_for_update()
    )
    if invitation is None or invitation.status != InvitationStatus.PENDING:
        raise NotFoundError("invitation_not_found", "Invitation not found")
    if invitation.expires_at <= datetime.now(UTC):
        raise AppError("invitation_expired", "Invitation has expired", 410)
    return invitation


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=201,
)
async def register(
    payload: RegisterRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> AuthSessionResponse:
    limiter: RateLimiter = request.app.state.rate_limiter
    ip_key = rate_limit_key("register-ip", get_client_ip(request))
    limit = await limiter.hit(ip_key, 10, 3600)
    if not limit.allowed:
        raise _rate_limited(limit.retry_after_s)

    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
        {"lock_key": f"user-email:{payload.email}"},
    )
    email_taken = await session.scalar(
        select(User.id).where(func.lower(User.email) == payload.email).limit(1)
    )
    if email_taken is not None:
        raise ConflictError("email_taken", "An account with this email already exists")

    now = datetime.now(UTC)
    user = User(
        email=payload.email,
        display_name=payload.full_name,
        password_hash=await anyio.to_thread.run_sync(hash_password, payload.password),
        email_verified_at=now if payload.invitation_token is not None else None,
    )
    session.add(user)
    await session.flush()

    invitation: Invitation | None = None
    if payload.invitation_token is not None:
        invitation = await _active_invitation(session, payload.invitation_token)
        if invitation.email != user.email:
            raise AppError(
                "invitation_email_mismatch",
                "Invitation email does not match the account email",
                403,
            )
        role = await session.get(Role, invitation.role_key)
        if role is None:
            raise NotFoundError("role_not_found", "Invitation role not found")
        organization_id = invitation.organization_id
        await add_member_to_default_workspace(
            session,
            organization_id=organization_id,
            user_id=user.id,
            role=invitation.role_key,
        )
        invitation.status = InvitationStatus.ACCEPTED
        invitation.responded_at = now
        invitation.responded_by_user_id = user.id
        workspace = await session.scalar(
            select(Workspace).where(
                Workspace.organization_id == organization_id,
                Workspace.is_default.is_(True),
            )
        )
        record_event(
            session,
            organization_id=organization_id,
            workspace_id=workspace.id if workspace else None,
            actor_user_id=user.id,
            action="invitation.accepted",
            target_type="invitation",
            target_id=invitation.id,
            metadata={"role": role.key, "role_name": role.name},
        )
    else:
        assert payload.organization is not None
        organization = await create_organization(
            session,
            owner=user,
            name=payload.organization.name,
            organization_type=payload.organization.organization_type,
        )
        organization_id = organization.id

    user_session, raw_session_token = await create_session(
        session,
        user,
        request,
        cast(Settings, request.app.state.settings),
        remember=False,
        active_organization_id=organization_id,
    )

    verification_token: str | None = None
    if invitation is None:
        verification_token = _new_verification_token(session, user.id)
    await session.commit()

    email_delivery: str | None = None
    if verification_token is not None:
        settings: Settings = request.app.state.settings
        content = verification_template(
            user.display_name, verification_token, settings.web_app_url
        )
        email_delivery = await deliver(
            cast(EmailSender, request.app.state.email_sender),
            as_message(user.email, content),
            user_id=str(user.id),
            kind="verification",
        )

    return AuthSessionResponse(
        session_token=raw_session_token,
        session_expires_at=user_session.expires_at,
        remember=user_session.remember,
        user=_user_read(user),
        active_organization_id=organization_id,
        email_delivery=email_delivery,
    )


@router.post("/login", response_model=AuthSessionResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> AuthSessionResponse:
    limiter: RateLimiter = request.app.state.rate_limiter
    email_key = rate_limit_key("login-email", payload.email)
    ip_key = rate_limit_key("login-ip", get_client_ip(request))
    email_limit = await limiter.check(email_key, 5, 900)
    ip_limit = await limiter.check(ip_key, 30, 900)
    if not email_limit.allowed or not ip_limit.allowed:
        retry_after_s = max(
            result.retry_after_s
            for result in (email_limit, ip_limit)
            if not result.allowed
        )
        raise _rate_limited(retry_after_s)

    user = await session.scalar(
        select(User).where(func.lower(User.email) == payload.email).limit(1)
    )
    password_hash = user.password_hash if user is not None else None
    if password_hash is None:
        await anyio.to_thread.run_sync(verify_dummy_password, payload.password)
        is_valid = False
    else:
        is_valid = await anyio.to_thread.run_sync(
            verify_password, payload.password, password_hash
        )
    if user is None or not user.is_active or not is_valid:
        await limiter.hit(email_key, 5, 900)
        await limiter.hit(ip_key, 30, 900)
        raise AppError("invalid_credentials", "Invalid email or password", 401)

    assert password_hash is not None
    user = await session.scalar(
        select(User)
        .where(User.id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if user is None or not user.is_active or user.password_hash != password_hash:
        await limiter.hit(email_key, 5, 900)
        await limiter.hit(ip_key, 30, 900)
        raise AppError("invalid_credentials", "Invalid email or password", 401)

    if needs_rehash(password_hash):
        user.password_hash = await anyio.to_thread.run_sync(
            hash_password, payload.password
        )
    now = datetime.now(UTC)
    user.last_login_at = now
    organization_id = await first_organization_id(session, user.id)
    user_session, raw_session_token = await create_session(
        session,
        user,
        request,
        cast(Settings, request.app.state.settings),
        remember=payload.remember,
        active_organization_id=organization_id,
    )
    await session.commit()
    await limiter.reset(email_key)
    return AuthSessionResponse(
        session_token=raw_session_token,
        session_expires_at=user_session.expires_at,
        remember=user_session.remember,
        user=_user_read(user),
        active_organization_id=organization_id,
    )


@router.post("/logout", status_code=204, response_model=None)
async def logout(
    principal: Principal = Depends(require_session),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    user_session = await session.get(UserSession, principal.session_id)
    if user_session is not None and user_session.revoked_at is None:
        user_session.revoked_at = datetime.now(UTC)
        await session.commit()
    return Response(status_code=204)


@router.get("/sessions", response_model=list[SessionRead])
async def list_sessions(
    principal: Principal = Depends(require_session),
    session: AsyncSession = Depends(get_db_session),
) -> list[SessionRead]:
    now = datetime.now(UTC)
    sessions = (
        await session.scalars(
            select(UserSession)
            .where(
                UserSession.user_id == principal.user_id,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
                UserSession.absolute_expires_at > now,
            )
            .order_by(UserSession.created_at.desc())
        )
    ).all()
    return [
        SessionRead(
            id=item.id,
            created_at=item.created_at,
            last_seen_at=item.last_seen_at,
            expires_at=item.expires_at,
            ip_address=item.ip_address,
            user_agent=item.user_agent,
            remember=item.remember,
            current=item.id == principal.session_id,
        )
        for item in sessions
    ]


@router.delete("/sessions/{session_id}", status_code=204, response_model=None)
async def delete_session(
    session_id: UUID,
    principal: Principal = Depends(require_session),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    user_session = await session.scalar(
        select(UserSession).where(
            UserSession.id == session_id,
            UserSession.user_id == principal.user_id,
        )
    )
    if user_session is None:
        raise NotFoundError("session_not_found", "Session not found")
    user_session.revoked_at = datetime.now(UTC)
    await session.commit()
    return Response(status_code=204)


@router.post("/verify-email")
async def verify_email(
    payload: TokenRequest,
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, bool]:
    token = await session.scalar(
        select(EmailVerificationToken)
        .where(EmailVerificationToken.token_hash == hash_token(payload.token))
        .with_for_update()
    )
    if token is None or token.consumed_at is not None:
        raise AppError("token_invalid", "Verification token is invalid", 400)
    now = datetime.now(UTC)
    if token.expires_at <= now:
        raise AppError("token_expired", "Verification token has expired", 400)
    user = await session.scalar(
        select(User).where(User.id == token.user_id).with_for_update()
    )
    if user is None:
        raise AppError("token_invalid", "Verification token is invalid", 400)
    user.email_verified_at = user.email_verified_at or now
    token.consumed_at = now
    await session.commit()
    return {"email_verified": True}


@router.post("/verify-email/resend", status_code=202)
async def resend_verification_email(
    request: Request,
    principal: Principal = Depends(require_session),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    user = await session.get(User, principal.user_id)
    if user is None:
        raise NotFoundError("user_not_found", "User not found")
    if user.email_verified_at is not None:
        raise ConflictError("email_already_verified", "Email is already verified")
    limiter: RateLimiter = request.app.state.rate_limiter
    result = await limiter.hit(
        rate_limit_key("verify-resend-user", str(user.id)), 3, 3600
    )
    if not result.allowed:
        raise _rate_limited(result.retry_after_s)
    now = datetime.now(UTC)
    await session.execute(
        update(EmailVerificationToken)
        .where(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    raw_token = new_token()
    session.add(
        EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            created_at=now,
            expires_at=now + timedelta(hours=24),
        )
    )
    await session.commit()
    settings: Settings = request.app.state.settings
    content = verification_template(user.display_name, raw_token, settings.web_app_url)
    delivery = await deliver(
        cast(EmailSender, request.app.state.email_sender),
        as_message(user.email, content),
        user_id=str(user.id),
        kind="verification",
    )
    return {"delivery": delivery}


@router.post("/password-reset/request", status_code=202)
async def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, object]:
    limiter: RateLimiter = request.app.state.rate_limiter
    email_key = rate_limit_key("password-reset-email", payload.email)
    ip_key = rate_limit_key("password-reset-ip", get_client_ip(request))
    email_limit = await limiter.hit(email_key, 3, 3600)
    ip_limit = await limiter.hit(ip_key, 10, 3600)
    if not email_limit.allowed or not ip_limit.allowed:
        return {}
    user = await session.scalar(
        select(User).where(
            func.lower(User.email) == payload.email,
            User.is_active.is_(True),
        )
    )
    if user is None:
        return {}
    now = datetime.now(UTC)
    await session.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    raw_token = new_token()
    session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            created_at=now,
            expires_at=now + timedelta(hours=1),
        )
    )
    await session.commit()
    settings: Settings = request.app.state.settings
    content = password_reset_template(
        user.display_name, raw_token, settings.web_app_url
    )
    await deliver(
        cast(EmailSender, request.app.state.email_sender),
        as_message(user.email, content),
        user_id=str(user.id),
        kind="password_reset",
    )
    return {}


@router.post("/password-reset/confirm", status_code=204, response_model=None)
async def confirm_password_reset(
    payload: PasswordResetConfirm,
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    token = await session.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.token_hash == hash_token(payload.token))
        .with_for_update()
    )
    if token is None or token.consumed_at is not None:
        raise AppError("token_invalid", "Password reset token is invalid", 400)
    now = datetime.now(UTC)
    if token.expires_at <= now:
        raise AppError("token_expired", "Password reset token has expired", 400)
    user = await session.get(User, token.user_id)
    if user is None:
        raise AppError("token_invalid", "Password reset token is invalid", 400)
    if payload.password.casefold() == user.email.casefold():
        raise AppError(
            "validation_error",
            "Request validation failed",
            422,
            details=[
                {
                    "field": "body.password",
                    "message": "password must not equal email",
                    "type": "value_error",
                }
            ],
        )
    user.password_hash = await anyio.to_thread.run_sync(hash_password, payload.password)
    user.email_verified_at = now
    token.consumed_at = now
    await session.execute(
        update(UserSession)
        .where(
            UserSession.user_id == user.id,
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    await session.commit()
    return Response(status_code=204)
