"""Per-entity-type attribute schemas and structural rules for the Universe Architect."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from app.models.enums import EntityType

ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
LongText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]
StringList = list[ShortText]

MAX_LIST_ITEMS = 20


class AttributesModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        if isinstance(value, str):
            return value or None
        return value

    @field_validator("*")
    @classmethod
    def _cap_list(cls, value: object) -> object:
        if isinstance(value, list) and len(value) > MAX_LIST_ITEMS:
            raise ValueError(f"at most {MAX_LIST_ITEMS} items are allowed")
        return value


class WorldAttributes(AttributesModel):
    world_kind: (
        Literal["planet", "moon", "dimension", "realm", "plane", "station", "other"]
        | None
    ) = None
    physics_notes: LongText | None = None
    climate: ShortText | None = None
    notable_features: StringList | None = None


class ContinentAttributes(AttributesModel):
    terrain: ShortText | None = None
    climate: ShortText | None = None
    population_description: ShortText | None = None
    notable_features: StringList | None = None


class RegionAttributes(AttributesModel):
    region_kind: (
        Literal["country", "province", "territory", "wilderness", "other"] | None
    ) = None
    terrain: ShortText | None = None
    climate: ShortText | None = None
    population_description: ShortText | None = None
    notable_features: StringList | None = None


class LocationAttributes(AttributesModel):
    location_kind: (
        Literal[
            "city",
            "town",
            "village",
            "fortress",
            "mountain",
            "ocean",
            "sea",
            "lake",
            "river",
            "desert",
            "forest",
            "island",
            "ruin",
            "landmark",
            "other",
        ]
        | None
    ) = None
    population_description: ShortText | None = None
    climate: ShortText | None = None
    notable_features: StringList | None = None


class CivilizationAttributes(AttributesModel):
    civilization_kind: (
        Literal[
            "empire",
            "kingdom",
            "tribe",
            "republic",
            "federation",
            "theocracy",
            "city_state",
            "clan",
            "guild",
            "other",
        ]
        | None
    ) = None
    origin: LongText | None = None
    territory_description: ShortText | None = None
    population_description: ShortText | None = None
    government: ShortText | None = None
    leadership: ShortText | None = None
    culture_summary: LongText | None = None
    language_summary: ShortText | None = None
    economy: LongText | None = None
    military: LongText | None = None
    beliefs_customs: LongText | None = None
    social_hierarchy: LongText | None = None
    historical_background: LongText | None = None


class CultureAttributes(AttributesModel):
    values: LongText | None = None
    traditions: LongText | None = None
    practices: LongText | None = None
    arts: LongText | None = None
    taboos: LongText | None = None


class LanguageAttributes(AttributesModel):
    script: ShortText | None = None
    phonology_notes: LongText | None = None
    sample_phrases: StringList | None = None


class HistoricalPeriodAttributes(AttributesModel):
    era_label: ShortText | None = None


class HistoricalEventAttributes(AttributesModel):
    event_kind: (
        Literal[
            "founding",
            "war",
            "revolution",
            "disaster",
            "discovery",
            "treaty",
            "birth",
            "death",
            "other",
        ]
        | None
    ) = None
    causes: LongText | None = None
    consequences: LongText | None = None


class RuleAttributes(AttributesModel):
    rule_category: (
        Literal[
            "physical",
            "magic",
            "technology",
            "supernatural",
            "social",
            "political",
            "economic",
            "temporal",
            "dimensional",
            "life_death",
            "reality",
            "custom",
        ]
        | None
    ) = None
    statement: LongText | None = None
    scope: LongText | None = None
    exceptions: LongText | None = None
    violation_consequences: LongText | None = None


class MagicSystemAttributes(AttributesModel):
    source_of_power: LongText | None = None
    practitioners: LongText | None = None
    limitations: LongText | None = None
    costs: LongText | None = None
    consequences: LongText | None = None
    forbidden_practices: LongText | None = None


class TechnologySystemAttributes(AttributesModel):
    tech_level: ShortText | None = None
    available_technology: LongText | None = None
    limitations: LongText | None = None
    energy_sources: LongText | None = None
    restrictions: LongText | None = None
    development_history: LongText | None = None


class SpeciesAttributes(AttributesModel):
    traits: LongText | None = None
    habitat: ShortText | None = None
    lifespan: ShortText | None = None
    sapience: Literal["sapient", "non_sapient", "unknown"] | None = None


class EcosystemAttributes(AttributesModel):
    climate: ShortText | None = None
    flora: LongText | None = None
    fauna: LongText | None = None


class ResourceAttributes(AttributesModel):
    resource_kind: ShortText | None = None
    scarcity: Literal["abundant", "common", "rare", "unique"] | None = None


class PhenomenonAttributes(AttributesModel):
    phenomenon_kind: ShortText | None = None
    danger_level: Literal["none", "low", "moderate", "high", "extreme"] | None = None
    effects: LongText | None = None


class CharacterAttributes(AttributesModel):
    role: ShortText | None = None
    affiliation_summary: ShortText | None = None


ENTITY_ATTRIBUTE_MODELS: dict[EntityType, type[AttributesModel]] = {
    EntityType.WORLD: WorldAttributes,
    EntityType.CONTINENT: ContinentAttributes,
    EntityType.REGION: RegionAttributes,
    EntityType.LOCATION: LocationAttributes,
    EntityType.CIVILIZATION: CivilizationAttributes,
    EntityType.CULTURE: CultureAttributes,
    EntityType.LANGUAGE: LanguageAttributes,
    EntityType.HISTORICAL_PERIOD: HistoricalPeriodAttributes,
    EntityType.HISTORICAL_EVENT: HistoricalEventAttributes,
    EntityType.RULE: RuleAttributes,
    EntityType.MAGIC_SYSTEM: MagicSystemAttributes,
    EntityType.TECHNOLOGY_SYSTEM: TechnologySystemAttributes,
    EntityType.SPECIES: SpeciesAttributes,
    EntityType.ECOSYSTEM: EcosystemAttributes,
    EntityType.RESOURCE: ResourceAttributes,
    EntityType.PHENOMENON: PhenomenonAttributes,
    EntityType.CHARACTER: CharacterAttributes,
}

ALLOWED_PARENTS: dict[EntityType, frozenset[EntityType | None]] = {
    EntityType.WORLD: frozenset({None}),
    EntityType.CONTINENT: frozenset({EntityType.WORLD}),
    EntityType.REGION: frozenset(
        {EntityType.WORLD, EntityType.CONTINENT, EntityType.REGION}
    ),
    EntityType.LOCATION: frozenset(
        {
            EntityType.WORLD,
            EntityType.CONTINENT,
            EntityType.REGION,
            EntityType.LOCATION,
        }
    ),
    EntityType.CIVILIZATION: frozenset({None, EntityType.WORLD}),
    EntityType.CULTURE: frozenset({None, EntityType.CIVILIZATION}),
    EntityType.LANGUAGE: frozenset({None, EntityType.CIVILIZATION, EntityType.CULTURE}),
    EntityType.HISTORICAL_PERIOD: frozenset({None, EntityType.HISTORICAL_PERIOD}),
    EntityType.HISTORICAL_EVENT: frozenset({None, EntityType.HISTORICAL_PERIOD}),
    EntityType.RULE: frozenset(
        {None, EntityType.MAGIC_SYSTEM, EntityType.TECHNOLOGY_SYSTEM}
    ),
    EntityType.MAGIC_SYSTEM: frozenset({None}),
    EntityType.TECHNOLOGY_SYSTEM: frozenset({None}),
    EntityType.SPECIES: frozenset({None, EntityType.WORLD}),
    EntityType.ECOSYSTEM: frozenset(
        {
            None,
            EntityType.WORLD,
            EntityType.CONTINENT,
            EntityType.REGION,
            EntityType.LOCATION,
        }
    ),
    EntityType.RESOURCE: frozenset(
        {
            None,
            EntityType.WORLD,
            EntityType.CONTINENT,
            EntityType.REGION,
            EntityType.LOCATION,
        }
    ),
    EntityType.PHENOMENON: frozenset(
        {
            None,
            EntityType.WORLD,
            EntityType.CONTINENT,
            EntityType.REGION,
            EntityType.LOCATION,
        }
    ),
    EntityType.CHARACTER: frozenset({None}),
}

PLACE_TYPES: frozenset[EntityType] = frozenset(
    {
        EntityType.WORLD,
        EntityType.CONTINENT,
        EntityType.REGION,
        EntityType.LOCATION,
        EntityType.ECOSYSTEM,
        EntityType.RESOURCE,
        EntityType.PHENOMENON,
    }
)

ATLAS_FEATURE_TYPES: frozenset[EntityType] = frozenset(
    {
        EntityType.CONTINENT,
        EntityType.REGION,
        EntityType.LOCATION,
        EntityType.ECOSYSTEM,
        EntityType.RESOURCE,
        EntityType.PHENOMENON,
        EntityType.CIVILIZATION,
        EntityType.HISTORICAL_EVENT,
    }
)

RULE_TYPES: frozenset[EntityType] = frozenset(
    {
        EntityType.RULE,
        EntityType.MAGIC_SYSTEM,
        EntityType.TECHNOLOGY_SYSTEM,
    }
)

LABELS: dict[EntityType, str] = {
    EntityType.WORLD: "World",
    EntityType.CONTINENT: "Continent",
    EntityType.REGION: "Region",
    EntityType.LOCATION: "Location",
    EntityType.CIVILIZATION: "Civilization",
    EntityType.CULTURE: "Culture",
    EntityType.LANGUAGE: "Language",
    EntityType.HISTORICAL_PERIOD: "Historical period",
    EntityType.HISTORICAL_EVENT: "Historical event",
    EntityType.RULE: "Rule",
    EntityType.MAGIC_SYSTEM: "Magic system",
    EntityType.TECHNOLOGY_SYSTEM: "Technology system",
    EntityType.SPECIES: "Species",
    EntityType.ECOSYSTEM: "Ecosystem",
    EntityType.RESOURCE: "Resource",
    EntityType.PHENOMENON: "Phenomenon",
    EntityType.CHARACTER: "Character",
}
