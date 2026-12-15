from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_principal, require_session
from app.auth.principal import Principal
from app.authz.catalog import PermissionKey, RoleKey
from app.authz.service import can_manage, load_organization_access, require
from app.core.errors import AppError, ConflictError, NotFoundError
from app.db.session import get_db_session
from app.models.identity import UserSession
from app.models.organization import Organization, OrganizationMembership
from app.models.rbac import Role, RolePermission
from app.models.user import User
from app.schemas.common import API_ERROR_RESPONSES
from app.schemas.organization import MemberRead, RoleRead, RoleUpdate
from app.services.audit_service import record_event

router = APIRouter(tags=["members"], responses=API_ERROR_RESPONSES)


async def _member(
    session: AsyncSession,
    organization_id: UUID,
    user_id: UUID,
    current_user_id: UUID,
) -> MemberRead:
    result = await session.execute(
        select(OrganizationMembership, User, Role)
        .join(User, User.id == OrganizationMembership.user_id)
        .join(Role, Role.key == OrganizationMembership.role)
        .where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user_id,
        )
    )
    row = result.one_or_none()
    if row is None:
        raise NotFoundError("member_not_found", "Organization member not found")
    membership, user, role = row
    return MemberRead(
        user_id=user.id,
        display_name=user.display_name,
        email=user.email,
        role=role.key,
        role_name=role.name,
        joined_at=membership.created_at,
        is_current_user=user.id == current_user_id,
    )


@router.get("/roles", response_model=list[RoleRead])
async def list_roles(
    principal: Principal = Depends(require_session),
    session: AsyncSession = Depends(get_db_session),
) -> list[RoleRead]:
    roles = (await session.scalars(select(Role).order_by(Role.rank.desc()))).all()
    result: list[RoleRead] = []
    for role in roles:
        permissions = list(
            await session.scalars(
                select(RolePermission.permission_key)
                .where(RolePermission.role_key == role.key)
                .order_by(RolePermission.permission_key)
            )
        )
        result.append(
            RoleRead(
                key=role.key,
                name=role.name,
                description=role.description,
                rank=role.rank,
                permissions=permissions,
            )
        )
    return result


@router.get("/organizations/{organization_id}/members", response_model=list[MemberRead])
async def list_members(
    organization_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[MemberRead]:
    access = await load_organization_access(session, principal, organization_id)
    require(access, PermissionKey.MEMBERS_READ)
    rows = await session.execute(
        select(OrganizationMembership, User, Role)
        .join(User, User.id == OrganizationMembership.user_id)
        .join(Role, Role.key == OrganizationMembership.role)
        .where(OrganizationMembership.organization_id == organization_id)
        .order_by(Role.rank.desc(), func.lower(User.display_name), User.id)
    )
    return [
        MemberRead(
            user_id=user.id,
            display_name=user.display_name,
            email=user.email,
            role=role.key,
            role_name=role.name,
            joined_at=membership.created_at,
            is_current_user=user.id == principal.user_id,
        )
        for membership, user, role in rows
    ]


@router.patch(
    "/organizations/{organization_id}/members/{user_id}", response_model=MemberRead
)
async def update_member_role(
    organization_id: UUID,
    user_id: UUID,
    payload: RoleUpdate,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> MemberRead:
    access = await load_organization_access(session, principal, organization_id)
    if user_id == principal.user_id:
        raise AppError("cannot_change_own_role", "You cannot change your own role", 403)
    membership = await session.scalar(
        select(OrganizationMembership)
        .where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user_id,
        )
        .with_for_update()
    )
    if membership is None:
        raise NotFoundError("member_not_found", "Organization member not found")
    target_role = await session.get(Role, membership.role)
    new_role = await session.get(Role, payload.role)
    if target_role is None:
        raise NotFoundError("role_not_found", "Role not found")
    if new_role is None:
        raise AppError("validation_error", "Role is not recognized", 422)
    can_manage(
        access,
        target_role.rank,
        new_role.rank,
        PermissionKey.MEMBERS_UPDATE_ROLE,
    )
    await session.scalar(
        select(Organization.id)
        .where(Organization.id == organization_id)
        .with_for_update(key_share=True)
    )
    if membership.role == RoleKey.OWNER.value and new_role.key != RoleKey.OWNER.value:
        owner_count = await session.scalar(
            select(func.count(OrganizationMembership.id)).where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.role == RoleKey.OWNER.value,
            )
        )
        if (owner_count or 0) <= 1:
            raise ConflictError(
                "last_owner", "The last organization owner cannot be demoted"
            )
    if membership.role != new_role.key:
        old_role = membership.role
        member = await session.get(User, user_id)
        if member is None:
            raise NotFoundError("member_not_found", "Organization member not found")
        membership.role = new_role.key
        record_event(
            session,
            organization_id=organization_id,
            workspace_id=None,
            actor_user_id=principal.user_id,
            action="member.role_changed",
            target_type="member",
            target_id=user_id,
            metadata={
                "member_name": member.display_name,
                "from": old_role,
                "from_name": target_role.name,
                "to": new_role.key,
                "to_name": new_role.name,
            },
        )
    await session.flush()
    response = await _member(session, organization_id, user_id, principal.user_id)
    await session.commit()
    return response


@router.delete(
    "/organizations/{organization_id}/members/{user_id}",
    status_code=204,
    response_model=None,
)
async def remove_member(
    organization_id: UUID,
    user_id: UUID,
    principal: Principal = Depends(get_principal),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    access = await load_organization_access(session, principal, organization_id)
    membership = await session.scalar(
        select(OrganizationMembership)
        .where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user_id,
        )
        .with_for_update()
    )
    if membership is None:
        raise NotFoundError("member_not_found", "Organization member not found")
    member = await session.get(User, user_id)
    if member is None:
        raise NotFoundError("member_not_found", "Organization member not found")
    target_role = await session.get(Role, membership.role)
    if target_role is None:
        raise NotFoundError("role_not_found", "Role not found")
    if user_id != principal.user_id:
        can_manage(
            access,
            target_role.rank,
            None,
            PermissionKey.MEMBERS_REMOVE,
        )
    await session.scalar(
        select(Organization.id)
        .where(Organization.id == organization_id)
        .with_for_update(key_share=True)
    )
    if membership.role == RoleKey.OWNER.value:
        owner_count = await session.scalar(
            select(func.count(OrganizationMembership.id)).where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.role == RoleKey.OWNER.value,
            )
        )
        if (owner_count or 0) <= 1:
            raise ConflictError(
                "last_owner", "The last organization owner cannot leave"
            )
    await session.execute(
        update(UserSession)
        .where(
            UserSession.user_id == user_id,
            UserSession.active_organization_id == organization_id,
        )
        .values(active_organization_id=None)
    )
    record_event(
        session,
        organization_id=organization_id,
        workspace_id=None,
        actor_user_id=principal.user_id,
        action="member.removed",
        target_type="member",
        target_id=user_id,
        metadata={"member_name": member.display_name},
    )
    await session.delete(membership)
    await session.commit()
    return Response(status_code=204)
