from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditEvent


def record_event(
    session: AsyncSession,
    *,
    organization_id: UUID,
    workspace_id: UUID | None,
    actor_user_id: UUID | None,
    action: str,
    target_type: str,
    target_id: UUID | None,
    metadata: dict[str, object],
) -> AuditEvent:
    event = AuditEvent(
        organization_id=organization_id,
        workspace_id=workspace_id,
        actor_user_id=actor_user_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        event_metadata=metadata,
    )
    session.add(event)
    return event
