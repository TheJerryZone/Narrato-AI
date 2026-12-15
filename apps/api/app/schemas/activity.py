from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class ActivityActor(BaseModel):
    id: UUID
    display_name: str


class ActivityItem(BaseModel):
    id: UUID
    action: str
    target_type: str
    target_id: UUID | None
    actor: ActivityActor | None
    metadata: dict[str, object]
    created_at: datetime


class ActivityResponse(BaseModel):
    items: list[ActivityItem]
