from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID
from zoneinfo import available_timezones

from pydantic import Field, field_validator, model_validator

from app.models.enums import OrganizationSize, OrganizationType
from app.schemas.auth import AuthUser
from app.schemas.common import RequestModel
from app.schemas.universe import LANGUAGE_TAG_PATTERN


def _validate_website(value: str | None) -> str | None:
    if value is None:
        return value
    parsed = urlsplit(value)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError("website must be an http or https URL")
    return value


class WorkspaceSummary(RequestModel):
    id: UUID
    name: str
    slug: str
    is_default: bool


class OrganizationSummary(RequestModel):
    id: UUID
    name: str
    slug: str
    organization_type: OrganizationType
    role: str
    role_name: str
    permissions: list[str]
    has_logo: bool
    workspaces: list[WorkspaceSummary]


class MeResponse(RequestModel):
    user: AuthUser
    organizations: list[OrganizationSummary]
    active_organization_id: UUID | None
    auth_mode: Literal["session", "development"]


class OrganizationCreate(RequestModel):
    name: str = Field(min_length=2, max_length=160)
    organization_type: OrganizationType
    description: str | None = Field(default=None, max_length=2000)
    industry: str | None = Field(default=None, max_length=120)
    size: OrganizationSize | None = None
    website: str | None = Field(default=None, max_length=2048)
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    preferred_language: str = Field(default="en", min_length=2, max_length=35)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("description", "industry", mode="before")
    @classmethod
    def trim_optional_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: str | None) -> str | None:
        return _validate_website(value)

    @field_validator("preferred_language")
    @classmethod
    def validate_language(cls, value: str) -> str:
        if not LANGUAGE_TAG_PATTERN.fullmatch(value):
            raise ValueError("must be a valid BCP-47 language tag")
        return value

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        if value not in available_timezones():
            raise ValueError("must be a valid IANA timezone")
        return value


class OrganizationUpdate(RequestModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    organization_type: OrganizationType | None = None
    description: str | None = Field(default=None, max_length=2000)
    industry: str | None = Field(default=None, max_length=120)
    size: OrganizationSize | None = None
    website: str | None = Field(default=None, max_length=2048)
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    preferred_language: str | None = Field(default=None, min_length=2, max_length=35)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("description", "industry", mode="before")
    @classmethod
    def trim_optional_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: str | None) -> str | None:
        return _validate_website(value)

    @field_validator("preferred_language")
    @classmethod
    def validate_language(cls, value: str | None) -> str | None:
        if value is not None and not LANGUAGE_TAG_PATTERN.fullmatch(value):
            raise ValueError("must be a valid BCP-47 language tag")
        return value

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is not None and value not in available_timezones():
            raise ValueError("must be a valid IANA timezone")
        return value

    @model_validator(mode="after")
    def reject_null_non_nullable_fields(self) -> "OrganizationUpdate":
        for field_name in (
            "name",
            "organization_type",
            "preferred_language",
            "timezone",
        ):
            if (
                field_name in self.model_fields_set
                and getattr(self, field_name) is None
            ):
                raise ValueError(f"{field_name} cannot be null")
        return self


class OrganizationRead(RequestModel):
    id: UUID
    name: str
    slug: str
    organization_type: OrganizationType
    description: str | None
    industry: str | None
    size: OrganizationSize | None
    website: str | None
    country: str | None
    preferred_language: str
    timezone: str
    has_logo: bool
    created_at: datetime
    updated_at: datetime
    member_count: int
    pending_invitation_count: int | None
    role: str
    permissions: list[str]


class ActiveOrganizationRequest(RequestModel):
    organization_id: UUID


class ActiveOrganizationResponse(RequestModel):
    active_organization_id: UUID


class RoleRead(RequestModel):
    key: str
    name: str
    description: str
    rank: int
    permissions: list[str]


class MemberRead(RequestModel):
    user_id: UUID
    display_name: str
    email: str
    role: str
    role_name: str
    joined_at: datetime
    is_current_user: bool


class RoleUpdate(RequestModel):
    role: str = Field(min_length=1, max_length=40)
