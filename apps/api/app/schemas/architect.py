from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import Field, ValidationInfo, field_validator

from app.models.enums import (
    AIGenerationKind,
    AIGenerationStatus,
    AISuggestionKind,
    AISuggestionStatus,
    AssetKind,
    AtlasGeometryType,
    AtlasLayerKind,
    CanonStatus,
    EntityOrigin,
    EntityType,
    UniverseGenre,
    UniverseStatus,
    UniverseType,
    VersionOperation,
    VersionSource,
    WorldConfiguration,
)
from app.schemas.common import RequestModel
from app.schemas.universe import LANGUAGE_TAG_PATTERN


def _clean(value: object, max_length: int) -> object:
    if not isinstance(value, str):
        return value
    trimmed = value.strip()
    return trimmed or None


class UniverseSettingsWrite(RequestModel):
    expected_version: int | None = None
    core_concept: str | None = Field(default=None, max_length=4000)
    subgenres: list[str] | None = None
    narrative_tone: str | None = Field(default=None, max_length=120)
    intended_audience: str | None = Field(default=None, max_length=120)
    inspiration_notes: str | None = Field(default=None, max_length=4000)
    world_configuration: WorldConfiguration | None = None
    world_configuration_notes: str | None = Field(default=None, max_length=2000)
    differentiator: str | None = Field(default=None, max_length=2000)
    central_conflict: str | None = Field(default=None, max_length=2000)
    world_uniqueness: str | None = Field(default=None, max_length=2000)
    defining_rules: str | None = Field(default=None, max_length=2000)
    audience_emotion: str | None = Field(default=None, max_length=2000)
    calendar_name: str | None = Field(default=None, max_length=80)
    time_unit_label: str | None = Field(default=None, max_length=40)
    epoch_label: str | None = Field(default=None, max_length=80)

    @field_validator(
        "core_concept",
        "narrative_tone",
        "intended_audience",
        "inspiration_notes",
        "world_configuration_notes",
        "differentiator",
        "central_conflict",
        "world_uniqueness",
        "defining_rules",
        "audience_emotion",
        "calendar_name",
        "time_unit_label",
        "epoch_label",
        mode="before",
    )
    @classmethod
    def clean(cls, value: object) -> object:
        return _clean(value, 4000)

    @field_validator("subgenres")
    @classmethod
    def validate_subgenres(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in value:
            item = item.strip()
            if not item or len(item) > 40:
                raise ValueError("subgenres must be 1-40 characters")
            key = item.lower()
            if key not in seen:
                seen.add(key)
                cleaned.append(item)
        if len(cleaned) > 8:
            raise ValueError("at most 8 subgenres")
        return cleaned or None


class UniverseSettingsRead(RequestModel):
    core_concept: str | None
    subgenres: list[str] | None
    narrative_tone: str | None
    intended_audience: str | None
    inspiration_notes: str | None
    world_configuration: WorldConfiguration | None
    world_configuration_notes: str | None
    differentiator: str | None
    central_conflict: str | None
    world_uniqueness: str | None
    defining_rules: str | None
    audience_emotion: str | None
    calendar_name: str
    time_unit_label: str
    epoch_label: str | None
    version: int
    updated_at: datetime


class UniverseBirthCreate(RequestModel):
    """Universe creation with architect identity ("Birth of a Universe")."""

    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    tagline: str | None = Field(default=None, max_length=200)
    genre: UniverseGenre
    custom_genre: str | None = Field(default=None, max_length=80)
    universe_type: UniverseType
    primary_language: str = Field(min_length=2, max_length=35)
    settings: UniverseSettingsWrite | None = None

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("description", "tagline", "custom_genre", mode="before")
    @classmethod
    def clean(cls, value: object) -> object:
        return _clean(value, 5000)

    @field_validator("primary_language")
    @classmethod
    def validate_language_tag(cls, value: str) -> str:
        if not LANGUAGE_TAG_PATTERN.fullmatch(value):
            raise ValueError("must be a valid BCP-47 language tag")
        return value


class UniverseUpdate(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    tagline: str | None = Field(default=None, max_length=200)
    genre: UniverseGenre | None = None
    custom_genre: str | None = Field(default=None, max_length=80)
    universe_type: UniverseType | None = None
    primary_language: str | None = Field(default=None, min_length=2, max_length=35)
    status: UniverseStatus | None = None

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("description", "tagline", "custom_genre", mode="before")
    @classmethod
    def clean(cls, value: object) -> object:
        return _clean(value, 5000)

    @field_validator("primary_language")
    @classmethod
    def validate_language_tag(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not LANGUAGE_TAG_PATTERN.fullmatch(value):
            raise ValueError("must be a valid BCP-47 language tag")
        return value


class UniverseDetail(RequestModel):
    id: UUID
    workspace_id: UUID
    organization_id: UUID
    name: str
    slug: str
    description: str | None
    tagline: str | None
    genre: UniverseGenre
    custom_genre: str | None
    universe_type: UniverseType
    primary_language: str
    status: UniverseStatus
    created_at: datetime
    updated_at: datetime
    settings: UniverseSettingsRead
    entity_counts: dict[str, int]
    relationship_count: int
    pending_suggestion_count: int


class EntityCreate(RequestModel):
    entity_type: EntityType
    name: str = Field(min_length=1, max_length=160)
    summary: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=20000)
    parent_id: UUID | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    canon_status: CanonStatus = CanonStatus.DRAFT
    importance: int | None = Field(default=None, ge=1, le=5)
    sort_key: float | None = None
    end_sort_key: float | None = None
    display_date: str | None = Field(default=None, max_length=120)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("summary", "description", "display_date", mode="before")
    @classmethod
    def clean(cls, value: object) -> object:
        return _clean(value, 20000)


class EntityUpdate(RequestModel):
    expected_version: int
    name: str | None = Field(default=None, min_length=1, max_length=160)
    summary: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=20000)
    parent_id: UUID | None = None
    move: bool = False
    attributes: dict[str, Any] | None = None
    canon_status: CanonStatus | None = None
    importance: int | None = Field(default=None, ge=1, le=5)
    sort_key: float | None = None
    end_sort_key: float | None = None
    display_date: str | None = Field(default=None, max_length=120)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("summary", "description", "display_date", mode="before")
    @classmethod
    def clean(cls, value: object) -> object:
        return _clean(value, 20000)


class EntityRead(RequestModel):
    id: UUID
    universe_id: UUID
    entity_type: EntityType
    name: str
    summary: str | None
    description: str | None
    parent_id: UUID | None
    attributes: dict[str, Any]
    canon_status: CanonStatus
    importance: int | None
    sort_key: float | None
    end_sort_key: float | None
    display_date: str | None
    origin: EntityOrigin
    version: int
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


class EntityStub(RequestModel):
    id: UUID
    entity_type: EntityType
    name: str


class EntityRelationshipRef(RequestModel):
    id: UUID
    relationship_type: str
    label: str | None
    is_directional: bool
    canon_status: CanonStatus
    other: EntityStub
    outgoing: bool


class EntityDetail(EntityRead):
    parent: EntityStub | None
    children: list[EntityStub]
    relationships: list[EntityRelationshipRef]
    atlas_feature_maps: list[UUID]
    asset_count: int


class RelationshipCreate(RequestModel):
    source_entity_id: UUID
    target_entity_id: UUID
    relationship_type: str = Field(min_length=1, max_length=40)
    label: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=4000)
    intensity: int | None = Field(default=None, ge=1, le=5)
    canon_status: CanonStatus = CanonStatus.DRAFT
    valid_from_sort_key: float | None = None
    valid_to_sort_key: float | None = None

    @field_validator("label", "description", mode="before")
    @classmethod
    def clean(cls, value: object) -> object:
        return _clean(value, 4000)


class RelationshipUpdate(RequestModel):
    expected_version: int
    label: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=4000)
    intensity: int | None = Field(default=None, ge=1, le=5)
    canon_status: CanonStatus | None = None
    valid_from_sort_key: float | None = None
    valid_to_sort_key: float | None = None

    @field_validator("label", "description", mode="before")
    @classmethod
    def clean(cls, value: object) -> object:
        return _clean(value, 4000)


class RelationshipRead(RequestModel):
    id: UUID
    universe_id: UUID
    source: EntityStub
    target: EntityStub
    relationship_type: str
    label: str | None
    description: str | None
    is_directional: bool
    intensity: int | None
    canon_status: CanonStatus
    valid_from_sort_key: float | None
    valid_to_sort_key: float | None
    origin: EntityOrigin
    version: int
    created_at: datetime
    updated_at: datetime


class RelationshipTypeRead(RequestModel):
    key: str
    label: str
    inverse_label: str | None
    directional: bool
    requires_label: bool
    source_types: list[str] | None
    target_types: list[str] | None


class VersionRead(RequestModel):
    id: UUID
    version: int
    operation: VersionOperation
    snapshot: dict[str, Any]
    changed_fields: list[str]
    actor_user_id: UUID | None
    source: VersionSource
    suggestion_id: UUID | None
    created_at: datetime


class TimelineCalendar(RequestModel):
    calendar_name: str
    time_unit_label: str
    epoch_label: str | None


class TimelineEvent(EntityRead):
    related_entity_ids: list[UUID]


class TimelineResponse(RequestModel):
    calendar: TimelineCalendar
    periods: list[EntityRead]
    events: list[TimelineEvent]


class GraphNode(RequestModel):
    id: UUID
    entity_type: EntityType
    name: str
    parent_id: UUID | None
    canon_status: CanonStatus
    degree: int


class GraphEdge(RequestModel):
    id: str
    source: UUID
    target: UUID
    relationship_type: str
    label: str | None
    is_directional: bool


class GraphResponse(RequestModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    truncated: bool


class InsightsResponse(RequestModel):
    isolated_entities: list[EntityStub]
    regions_without_history: list[EntityStub]
    events_outside_period: list[EntityStub]
    rules_without_scope: list[EntityStub]
    counts: dict[str, int]


class AtlasMapCreate(RequestModel):
    world_entity_id: UUID
    name: str = Field(min_length=1, max_length=160)
    width: float = Field(default=1000.0, gt=0, le=100000)
    height: float = Field(default=1000.0, gt=0, le=100000)
    unit_label: str = Field(default="league", min_length=1, max_length=40)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class AtlasMapUpdate(RequestModel):
    expected_version: int
    name: str | None = Field(default=None, min_length=1, max_length=160)
    width: float | None = Field(default=None, gt=0, le=100000)
    height: float | None = Field(default=None, gt=0, le=100000)
    unit_label: str | None = Field(default=None, min_length=1, max_length=40)
    background_asset_id: UUID | None = None
    set_background: bool = False


class AtlasMapRead(RequestModel):
    id: UUID
    universe_id: UUID
    world_entity_id: UUID
    name: str
    width: float
    height: float
    unit_label: str
    background_asset_id: UUID | None
    version: int
    created_at: datetime
    updated_at: datetime


class AtlasLayerWrite(RequestModel):
    name: str = Field(min_length=1, max_length=80)
    kind: AtlasLayerKind = AtlasLayerKind.CUSTOM
    color: str = Field(default="#8fb4ff", pattern=r"^#[0-9a-fA-F]{6}$")
    sort_order: int = Field(default=0, ge=0, le=1000)
    is_visible_default: bool = True

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class AtlasLayerRead(AtlasLayerWrite):
    id: UUID
    map_id: UUID
    created_at: datetime
    updated_at: datetime


Coordinates = list[list[float]] | list[float]


class AtlasFeatureWrite(RequestModel):
    layer_id: UUID
    geometry_type: AtlasGeometryType
    coordinates: Coordinates
    label_override: str | None = Field(default=None, max_length=160)
    style: dict[str, Any] = Field(default_factory=dict)

    @field_validator("label_override", mode="before")
    @classmethod
    def clean(cls, value: object) -> object:
        return _clean(value, 160)

    @field_validator("coordinates")
    @classmethod
    def validate_geometry(cls, value: object, info: ValidationInfo) -> object:
        geometry_type = info.data.get("geometry_type")
        if geometry_type is None:
            return value
        points = _flatten(value)
        if geometry_type == AtlasGeometryType.POINT:
            if (
                isinstance(value, list)
                and len(value) == 2
                and all(isinstance(v, int | float) for v in value)
            ):
                pass
            else:
                raise ValueError("a point must be [x, y]")
            if len(points) != 2:
                raise ValueError("a point must be [x, y]")
        elif geometry_type == AtlasGeometryType.POLYLINE and len(points) // 2 < 2:
            raise ValueError("a polyline needs at least 2 points")
        elif geometry_type == AtlasGeometryType.POLYGON and len(points) // 2 < 3:
            raise ValueError("a polygon needs at least 3 points")
        if len(points) // 2 > 500:
            raise ValueError("at most 500 points")
        if any(
            not isinstance(v, int | float)
            or v != v
            or v in (float("inf"), float("-inf"))
            for v in points
        ):
            raise ValueError("coordinates must be finite numbers")
        return value


def _flatten(value: object) -> list[float]:
    if isinstance(value, list) and value and isinstance(value[0], list):
        flat: list[float] = []
        for pair in value:
            if not isinstance(pair, list) or len(pair) != 2:
                raise ValueError("each coordinate must be [x, y]")
            flat.extend(pair)
        return flat
    if isinstance(value, list):
        return list(value)  # point form
    raise ValueError("coordinates must be [x, y] or [[x, y], ...]")


class AtlasFeatureRead(RequestModel):
    entity_id: UUID
    layer_id: UUID
    geometry_type: AtlasGeometryType
    coordinates: Coordinates
    label_override: str | None
    style: dict[str, Any]
    entity_name: str
    entity_type: EntityType
    entity_summary: str | None
    canon_status: CanonStatus


class AtlasRouteRead(RequestModel):
    relationship_id: UUID
    source_entity_id: UUID
    target_entity_id: UUID
    label: str | None


class AtlasMapDetail(AtlasMapRead):
    layers: list[AtlasLayerRead]
    features: list[AtlasFeatureRead]
    routes: list[AtlasRouteRead]


class AssetRead(RequestModel):
    id: UUID
    universe_id: UUID
    entity_id: UUID | None
    kind: AssetKind
    title: str
    description: str | None
    original_filename: str
    content_type: str
    size_bytes: int
    uploaded_by_user_id: UUID | None
    created_at: datetime
    updated_at: datetime


class AssetUpdate(RequestModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    kind: AssetKind | None = None
    entity_id: UUID | None = None
    move_entity: bool = False

    @field_validator("title", mode="before")
    @classmethod
    def trim_title(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("description", mode="before")
    @classmethod
    def clean(cls, value: object) -> object:
        return _clean(value, 2000)


class ImportIssue(RequestModel):
    path: str
    message: str


class ImportReport(RequestModel):
    valid: bool
    entity_counts: dict[str, int]
    relationship_count: int
    map_count: int
    asset_count: int
    errors: list[ImportIssue]
    warnings: list[str]


class UniverseExportDocument(RequestModel):
    format: str
    format_version: int
    exported_at: datetime
    universe: dict[str, Any]
    entities: list[dict[str, Any]]
    relationships: list[dict[str, Any]]
    atlas: dict[str, Any]
    assets: list[dict[str, Any]]
    characters: dict[str, Any] = Field(default_factory=dict)


class ImportResult(RequestModel):
    universe_id: UUID
    universe_name: str
    report: ImportReport


class GenerationCreate(RequestModel):
    kind: AIGenerationKind
    instruction: str | None = Field(default=None, max_length=4000)
    focus_entity_ids: list[UUID] | None = None
    target_parent_id: UUID | None = None
    count: int | None = Field(default=None, ge=1, le=12)

    @field_validator("instruction", mode="before")
    @classmethod
    def clean(cls, value: object) -> object:
        return _clean(value, 4000)

    @field_validator("kind")
    @classmethod
    def worldbuilding_only(cls, value: AIGenerationKind) -> AIGenerationKind:
        if value.value.startswith("character_"):
            raise ValueError("use the character endpoints for character generation")
        return value

    @field_validator("focus_entity_ids")
    @classmethod
    def cap_focus(cls, value: list[UUID] | None) -> list[UUID] | None:
        if value is not None and len(value) > 20:
            raise ValueError("at most 20 focus entities")
        return value


class GenerationRead(RequestModel):
    id: UUID
    universe_id: UUID
    kind: AIGenerationKind
    instruction: str | None
    provider: str
    model: str
    status: AIGenerationStatus
    validation_issues: list[dict[str, Any]]
    error_code: str | None
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int | None
    requested_by_user_id: UUID | None
    created_at: datetime


class SuggestionRead(RequestModel):
    id: UUID
    universe_id: UUID
    generation_id: UUID
    kind: AISuggestionKind
    temp_key: str | None
    payload: dict[str, Any]
    edited_payload: dict[str, Any] | None
    base_version: int | None
    status: AISuggestionStatus
    rationale: str | None
    reviewed_at: datetime | None
    result_entity_id: UUID | None
    result_relationship_id: UUID | None
    created_at: datetime


class GenerationDetail(GenerationRead):
    suggestions: list[SuggestionRead]


class GenerationResponse(RequestModel):
    generation: GenerationRead
    suggestions: list[SuggestionRead]


class SuggestionApprove(RequestModel):
    edited_payload: dict[str, Any] | None = None
    canon_status: CanonStatus | None = None


class SuggestionApproveBatch(RequestModel):
    suggestion_ids: list[UUID] = Field(min_length=1, max_length=60)
    canon_status: CanonStatus | None = None


class BatchApproveError(RequestModel):
    suggestion_id: UUID
    code: str
    message: str


class BatchApproveResult(RequestModel):
    applied: list[UUID]
    errors: list[BatchApproveError]


class SuggestionReject(RequestModel):
    note: str | None = Field(default=None, max_length=500)


class AskRequest(RequestModel):
    question: str = Field(min_length=3, max_length=2000)
    focus_entity_ids: list[UUID] | None = None

    @field_validator("question", mode="before")
    @classmethod
    def clean(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("focus_entity_ids")
    @classmethod
    def cap_focus(cls, value: list[UUID] | None) -> list[UUID] | None:
        if value is not None and len(value) > 20:
            raise ValueError("at most 20 focus entities")
        return value


class AskReference(RequestModel):
    entity_id: UUID
    name: str
    entity_type: EntityType


class AskResponse(RequestModel):
    generation_id: UUID
    answer: str
    references: list[AskReference]
    suggestions: list[SuggestionRead]


class AIStatusResponse(RequestModel):
    available: bool
    provider: str | None
    model: str | None
    image_available: bool
    image_model: str | None
    image_last_error: str | None
