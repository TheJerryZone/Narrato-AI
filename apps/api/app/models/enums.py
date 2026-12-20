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
    DARK_FANTASY = "dark_fantasy"
    CYBERPUNK = "cyberpunk"
    POST_APOCALYPTIC = "post_apocalyptic"
    ANIME_MANGA = "anime_manga"
    SUPERHERO = "superhero"
    HYBRID = "hybrid"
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


class WorldConfiguration(StrEnum):
    SINGLE_PLANET = "single_planet"
    MULTIPLE_PLANETS = "multiple_planets"
    MULTIPLE_DIMENSIONS = "multiple_dimensions"
    GALAXY = "galaxy"
    PARALLEL_REALITIES = "parallel_realities"
    ABSTRACT = "abstract"
    CUSTOM = "custom"


class EntityType(StrEnum):
    WORLD = "world"
    CONTINENT = "continent"
    REGION = "region"
    LOCATION = "location"
    CIVILIZATION = "civilization"
    CULTURE = "culture"
    LANGUAGE = "language"
    HISTORICAL_PERIOD = "historical_period"
    HISTORICAL_EVENT = "historical_event"
    RULE = "rule"
    MAGIC_SYSTEM = "magic_system"
    TECHNOLOGY_SYSTEM = "technology_system"
    SPECIES = "species"
    ECOSYSTEM = "ecosystem"
    RESOURCE = "resource"
    PHENOMENON = "phenomenon"
    CHARACTER = "character"


class CanonStatus(StrEnum):
    DRAFT = "draft"
    CANON = "canon"
    RETCONNED = "retconned"


class EntityOrigin(StrEnum):
    MANUAL = "manual"
    AI = "ai"
    IMPORT = "import"


class VersionOperation(StrEnum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    RESTORE = "restore"
    REVERT = "revert"


class VersionSource(StrEnum):
    MANUAL = "manual"
    AI_SUGGESTION = "ai_suggestion"
    IMPORT = "import"


class AIGenerationKind(StrEnum):
    CONCEPT = "concept"
    WORLD = "world"
    GEOGRAPHY = "geography"
    CIVILIZATIONS = "civilizations"
    HISTORY = "history"
    RULES = "rules"
    ENVIRONMENT = "environment"
    RELATIONSHIPS = "relationships"
    CONSISTENCY = "consistency"
    QUESTION = "question"


class AIGenerationStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class AISuggestionKind(StrEnum):
    CREATE_ENTITY = "create_entity"
    UPDATE_ENTITY = "update_entity"
    UPDATE_SETTINGS = "update_settings"
    CREATE_RELATIONSHIP = "create_relationship"


class AISuggestionStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class AtlasLayerKind(StrEnum):
    POLITICAL = "political"
    PHYSICAL = "physical"
    HISTORICAL = "historical"
    CULTURAL = "cultural"
    CUSTOM = "custom"


class AtlasGeometryType(StrEnum):
    POINT = "point"
    POLYGON = "polygon"
    POLYLINE = "polyline"


class AssetKind(StrEnum):
    REFERENCE_ART = "reference_art"
    MAP_ILLUSTRATION = "map_illustration"
    DOCUMENT = "document"
    OTHER = "other"


def enum_type(enum_class: type[StrEnum], name: str) -> Enum:
    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        values_callable=lambda members: [member.value for member in members],
    )
