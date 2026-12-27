import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from app.models.enums import OrganizationType
from app.schemas.common import RequestModel

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(value: object) -> object:
    if isinstance(value, str):
        return value.strip().lower()
    return value


def validate_email(value: str) -> str:
    if not _EMAIL_PATTERN.fullmatch(value):
        raise ValueError("must be a valid email address")
    return value


class AuthUser(RequestModel):
    id: UUID
    email: str
    display_name: str
    email_verified: bool


class OrganizationRegistration(RequestModel):
    name: str = Field(min_length=2, max_length=160)
    organization_type: OrganizationType

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class RegisterRequest(RequestModel):
    full_name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=12, max_length=128)
    accept_terms: Literal[True]
    organization: OrganizationRegistration | None = None
    invitation_token: str | None = Field(default=None, min_length=1, max_length=512)
    # An account for reading only, with no organization.
    reader: bool = False

    @field_validator("full_name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return normalize_email(value)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return validate_email(value)

    @model_validator(mode="after")
    def validate_registration_path(self) -> "RegisterRequest":
        paths = (self.organization, self.invitation_token, self.reader or None)
        if sum(path is not None for path in paths) != 1:
            raise ValueError(
                "provide exactly one of organization, invitation_token or reader"
            )
        if self.password.casefold() == self.email.casefold():
            raise ValueError("password must not equal email")
        return self


class LoginRequest(RequestModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)
    remember: bool = False

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return normalize_email(value)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return validate_email(value)


class AuthSessionResponse(RequestModel):
    session_token: str
    session_expires_at: datetime
    remember: bool
    user: AuthUser
    active_organization_id: UUID | None
    email_delivery: Literal["sent", "failed", "disabled"] | None = None


class SessionRead(RequestModel):
    id: UUID
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    ip_address: str | None
    user_agent: str | None
    remember: bool
    current: bool


class TokenRequest(RequestModel):
    token: str = Field(min_length=1, max_length=512)


class PasswordResetRequest(RequestModel):
    email: str = Field(min_length=3, max_length=320)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return normalize_email(value)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return validate_email(value)


class PasswordResetConfirm(RequestModel):
    token: str = Field(min_length=1, max_length=512)
    password: str = Field(min_length=12, max_length=128)
