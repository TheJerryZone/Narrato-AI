from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditEvent
from app.models.user import User
from app.schemas.activity import ActivityActor, ActivityItem


async def list_activity(
    session: AsyncSession,
    workspace_id: UUID,
    limit: int,
) -> list[ActivityItem]:
    result = await session.execute(
        select(AuditEvent, User)
        .outerjoin(User, User.id == AuditEvent.actor_user_id)
        .where(AuditEvent.workspace_id == workspace_id)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .limit(limit)
    )
    return [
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
