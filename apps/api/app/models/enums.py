from enum import StrEnum

from sqlalchemy import Enum


class OrganizationType(StrEnum):
    MANGA_PUBLISHER = "manga_publisher"
    COMIC_PUBLISHER = "comic_publisher"
    ANIMATION_STUDIO = "animation_studio"
    GAME_STUDIO = "game_studio"
    ENTERTAINMENT_COMPANY = "entertainment_company"
    INDEPENDENT_STUDIO = "independent_studio"
    CREATIVE_AGENCY = "creative_agency"
    OTHER = "other"


class OrganizationSize(StrEnum):
    SIZE_1_10 = "1_10"
    SIZE_11_50 = "11_50"
    SIZE_51_200 = "51_200"
    SIZE_201_1000 = "201_1000"
    SIZE_1001_PLUS = "1001_plus"


class InvitationStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    REVOKED = "revoked"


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
