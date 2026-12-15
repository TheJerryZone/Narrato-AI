from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.auth import normalize_email, validate_email
from app.schemas.common import RequestModel

InvitationStatusRead = Literal["pending", "accepted", "declined", "revoked", "expired"]


class InvitationCreate(RequestModel):
    email: str = Field(min_length=3, max_length=320)
    role: str = Field(min_length=1, max_length=40)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return normalize_email(value)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return validate_email(value)


class InvitationRead(RequestModel):
    id: UUID
    email: str
    role: str
    role_name: str
    status: InvitationStatusRead
    invited_by_name: str | None
    expires_at: datetime
    last_sent_at: datetime
    send_count: int
    created_at: datetime


class InvitationCreateResponse(RequestModel):
    invitation: InvitationRead
    delivery: Literal["sent", "failed", "disabled"]


class InvitationPreview(RequestModel):
    organization_name: str
    organization_type: str
    role: str
    role_name: str
    email: str
    invited_by_name: str | None
    expires_at: datetime


class InvitationAcceptResponse(RequestModel):
    organization_id: UUID
