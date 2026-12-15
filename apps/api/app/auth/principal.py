from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Principal:
    user_id: UUID
    email: str
    session_id: UUID | None = None
    active_organization_id: UUID | None = None
    email_verified: bool = False
