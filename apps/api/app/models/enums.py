from enum import StrEnum

from sqlalchemy import Enum


class OrganizationRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class UniverseRole(StrEnum):
    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"


class UniverseGenre(StrEnum):
    FANTASY = "fantasy"
    SCIENCE_FICTION = "science_fiction"
    ACTION = "action"
    ADVENTURE = "adventure"
    DRAMA = "drama"
    ROMANCE = "romance"
    MYSTERY = "mystery"
    THRILLER = "thriller"
    HORROR = "horror"
    COMEDY = "comedy"
    SLICE_OF_LIFE = "slice_of_life"
    HISTORICAL = "historical"
    SUPERNATURAL = "supernatural"
    SPORTS = "sports"
    OTHER = "other"


class UniverseType(StrEnum):
    ORIGINAL = "original"
    ADAPTATION = "adaptation"
    EXPANSION = "expansion"
    SHARED_UNIVERSE = "shared_universe"


class UniverseStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


def enum_type(enum_class: type[StrEnum], name: str) -> Enum:
    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        values_callable=lambda members: [member.value for member in members],
    )
