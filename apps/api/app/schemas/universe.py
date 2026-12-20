import re
from datetime import datetime
from uuid import UUID

from pydantic import Field, field_validator

from app.models.enums import UniverseGenre, UniverseStatus, UniverseType
from app.schemas.common import RequestModel

LANGUAGE_TAG_PATTERN = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")


class UniverseCreate(RequestModel):
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    tagline: str | None = Field(default=None, max_length=200)
    genre: UniverseGenre
    custom_genre: str | None = Field(default=None, max_length=80)
    universe_type: UniverseType
    primary_language: str = Field(min_length=2, max_length=35)
    settings: dict[str, object] | None = None

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("description", "tagline", "custom_genre", mode="before")
    @classmethod
    def trim_description(cls, value: object) -> object:
        if isinstance(value, str):
            trimmed = value.strip()
            return trimmed or None
        return value

    @field_validator("primary_language")
    @classmethod
    def validate_language_tag(cls, value: str) -> str:
        if not LANGUAGE_TAG_PATTERN.fullmatch(value):
            raise ValueError("must be a valid BCP-47 language tag")
        return value


class CreatorRead(RequestModel):
    id: UUID
    display_name: str


class UniverseRead(RequestModel):
    id: UUID
    workspace_id: UUID
    organization_id: UUID
    name: str
    slug: str
    description: str | None
    tagline: str | None = None
    genre: UniverseGenre
    custom_genre: str | None = None
    universe_type: UniverseType
    primary_language: str
    status: UniverseStatus
    created_by: CreatorRead | None
    created_at: datetime
    updated_at: datetime
