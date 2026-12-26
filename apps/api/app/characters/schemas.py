from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import Field, model_validator

from app.characters.sections import (
    AppearanceSection,
    DimensionsSection,
    IdentitySection,
    PersonalitySection,
    PsychologySection,
    PurposeSection,
    SectionKey,
    VoiceSection,
)
from app.models.enums import (
    AbilityStatus,
    ArcKind,
    CanonStatus,
    EntityOrigin,
    FindingSeverity,
    FindingStatus,
    GoalStatus,
    MemoryCategory,
    ReferenceSlot,
    StateKind,
    TruthStatus,
    VariantKind,
    VersionOperation,
    VersionSource,
)
from app.schemas.architect import EntityRead, RelationshipRead, SuggestionRead
from app.schemas.common import RequestModel


class ProfileSections(RequestModel):
    identity: IdentitySection = IdentitySection()
    personality: PersonalitySection = PersonalitySection()
    dimensions: DimensionsSection = DimensionsSection()
    psychology: PsychologySection = PsychologySection()
    purpose: PurposeSection = PurposeSection()
    appearance: AppearanceSection = AppearanceSection()
    voice: VoiceSection = VoiceSection()


class ProfileRead(ProfileSections):
    version: int
    updated_at: datetime


class CharacterCreate(ProfileSections):
    name: str = Field(min_length=1, max_length=160)
    summary: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=20000)
    canon_status: CanonStatus = CanonStatus.DRAFT


class ProfileUpdate(RequestModel):
    """Each provided section replaces the stored one."""

    expected_version: int
    identity: IdentitySection | None = None
    personality: PersonalitySection | None = None
    dimensions: DimensionsSection | None = None
    psychology: PsychologySection | None = None
    purpose: PurposeSection | None = None
    appearance: AppearanceSection | None = None
    voice: VoiceSection | None = None


class ProfileVersionRead(RequestModel):
    version: int
    operation: VersionOperation
    source: VersionSource
    changed_sections: list[str]
    snapshot: dict[str, Any]
    actor_user_id: UUID | None
    created_at: datetime


class ItemRead(RequestModel):
    id: UUID
    version: int
    origin: EntityOrigin
    created_at: datetime
    updated_at: datetime


class Versioned(RequestModel):
    expected_version: int


class MemoryWrite(RequestModel):
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=8000)
    category: MemoryCategory
    truth_status: TruthStatus = TruthStatus.UNVERIFIED
    actual_truth: str | None = Field(default=None, max_length=4000)
    emotional_impact: str | None = Field(default=None, max_length=300)
    sort_key: float | None = None
    display_date: str | None = Field(default=None, max_length=120)
    event_entity_id: UUID | None = None
    location_entity_id: UUID | None = None


class MemoryUpdate(MemoryWrite, Versioned):
    pass


class MemoryRead(MemoryWrite, ItemRead):
    pass


class AbilityWrite(RequestModel):
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    limits: str | None = Field(default=None, max_length=4000)
    status: AbilityStatus = AbilityStatus.HAS
    system_entity_id: UUID | None = None


class AbilityUpdate(AbilityWrite, Versioned):
    pass


class AbilityRead(AbilityWrite, ItemRead):
    pass


class GoalWrite(RequestModel):
    title: str = Field(min_length=1, max_length=200)
    motivation: str | None = Field(default=None, max_length=4000)
    stakes: str | None = Field(default=None, max_length=4000)
    status: GoalStatus = GoalStatus.ACTIVE


class GoalUpdate(GoalWrite, Versioned):
    pass


class GoalRead(GoalWrite, ItemRead):
    pass


class ArcWrite(RequestModel):
    title: str = Field(min_length=1, max_length=160)
    kind: ArcKind
    custom_kind: str | None = Field(default=None, max_length=80)
    premise: str | None = Field(default=None, max_length=4000)
    canon_status: CanonStatus = CanonStatus.DRAFT

    @model_validator(mode="after")
    def _custom_needs_name(self) -> "ArcWrite":
        if self.kind == ArcKind.CUSTOM and not self.custom_kind:
            raise ValueError("a custom arc needs a name for its structure")
        return self


class ArcUpdate(ArcWrite, Versioned):
    pass


class StateWrite(RequestModel):
    arc_id: UUID
    kind: StateKind
    position: int = Field(ge=0, le=10000)
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    inner_state: str | None = Field(default=None, max_length=4000)
    outer_state: str | None = Field(default=None, max_length=4000)
    story_label: str | None = Field(default=None, max_length=160)
    chapter_label: str | None = Field(default=None, max_length=160)
    sort_key: float | None = None
    event_entity_id: UUID | None = None


class StateUpdate(StateWrite, Versioned):
    pass


class StateRead(StateWrite, ItemRead):
    profile_snapshot: dict[str, Any]


class ArcRead(ArcWrite, ItemRead):
    states: list[StateRead] = []


class DialogueSampleWrite(RequestModel):
    context: str | None = Field(default=None, max_length=300)
    line: str = Field(min_length=1, max_length=4000)


class DialogueSampleUpdate(DialogueSampleWrite, Versioned):
    pass


class DialogueSampleRead(DialogueSampleWrite, ItemRead):
    approved: bool


class VisualReferenceWrite(RequestModel):
    asset_id: UUID
    slot: ReferenceSlot
    look_label: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=4000)
    generation_instructions: str | None = Field(default=None, max_length=4000)


class VisualReferenceUpdate(VisualReferenceWrite, Versioned):
    pass


class VisualReferenceRead(VisualReferenceWrite, ItemRead):
    approved: bool
    generation_id: UUID | None


class ApprovalWrite(RequestModel):
    expected_version: int
    approved: bool


class PerspectiveWrite(RequestModel):
    expected_version: int = 0
    perceived_as: str | None = Field(default=None, max_length=120)
    trust: int | None = Field(default=None, ge=0, le=100)
    feelings: str | None = Field(default=None, max_length=4000)
    hidden_truth: str | None = Field(default=None, max_length=4000)


class PerspectiveRead(RequestModel):
    character_id: UUID
    relationship_id: UUID
    perceived_as: str | None
    trust: int | None
    feelings: str | None
    hidden_truth: str | None
    version: int


class RelationshipEventWrite(RequestModel):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    status_after: str | None = Field(default=None, max_length=120)
    is_secret: bool = False
    sort_key: float | None = None
    display_date: str | None = Field(default=None, max_length=120)


class RelationshipEventUpdate(RelationshipEventWrite, Versioned):
    pass


class RelationshipEventRead(RelationshipEventWrite, ItemRead):
    relationship_id: UUID


class CharacterRelationRead(RequestModel):
    relationship: RelationshipRead
    perspectives: list[PerspectiveRead]
    events: list[RelationshipEventRead]


class VariantCreate(RequestModel):
    name: str = Field(min_length=1, max_length=160)
    kind: VariantKind
    divergence: str | None = Field(default=None, max_length=4000)
    copy_memories: bool = True


class VariantRead(RequestModel):
    character_id: UUID
    name: str
    kind: VariantKind
    divergence: str | None
    original_character_id: UUID
    original_name: str
    original_version: int
    created_at: datetime


class CharacterCard(RequestModel):
    id: UUID
    name: str
    summary: str | None
    canon_status: CanonStatus
    character_type: str | None
    nature: str | None
    occupation: str | None
    primary_asset_id: UUID | None
    variant_of: UUID | None
    variant_kind: VariantKind | None
    updated_at: datetime


class InteractionLine(RequestModel):
    speaker_id: UUID
    line: str
    action: str | None = None
    subtext: str | None = None


class InteractionRead(ItemRead):
    scenario: str
    settings: dict[str, Any]
    participants: list[UUID]
    transcript: list[InteractionLine]
    outcome: str | None
    approved: bool
    generation_id: UUID | None


class FindingRead(RequestModel):
    id: UUID
    area: str
    severity: FindingSeverity
    summary: str
    evidence: list[dict[str, Any]]
    explanations: list[str]
    correction: str | None
    proposed_change: dict[str, Any] | None
    status: FindingStatus
    resolution_note: str | None
    updated_at: datetime


class ReportRead(RequestModel):
    id: UUID
    character_id: UUID
    source_title: str | None
    profile_version: int
    ai_checked: bool
    created_at: datetime
    findings: list[FindingRead]


class FindingResolve(RequestModel):
    status: FindingStatus
    note: str | None = Field(default=None, max_length=500)
    apply_change: bool = False


class CharacterDossier(RequestModel):
    entity: EntityRead
    profile: ProfileRead
    ties: list[RelationshipRead]
    relations: list[CharacterRelationRead]
    memories: list[MemoryRead]
    abilities: list[AbilityRead]
    goals: list[GoalRead]
    arcs: list[ArcRead]
    references: list[VisualReferenceRead]
    dialogue_samples: list[DialogueSampleRead]
    variant_of: VariantRead | None
    variants: list[VariantRead]


class DevelopRequest(RequestModel):
    focus: SectionKey | None = None
    task: str = Field(pattern="^(section|backstory|relationships|arc)$")
    instruction: str | None = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def _section_focus(self) -> "DevelopRequest":
        if self.task == "section" and self.focus is None:
            raise ValueError("focus is required for a section")
        return self


class ConceptRequest(RequestModel):
    instruction: str = Field(min_length=3, max_length=4000)


class CharacterAskRequest(RequestModel):
    question: str = Field(min_length=3, max_length=4000)


class AnswerPart(RequestModel):
    kind: str
    text: str
    references: list[dict[str, str]]


class CharacterAnswer(RequestModel):
    generation_id: UUID
    parts: list[AnswerPart]


class DialogueRequest(RequestModel):
    situation: str = Field(min_length=3, max_length=2000)
    count: int = Field(default=3, ge=1, le=6)


class SimulationRequest(RequestModel):
    participant_ids: list[UUID] = Field(min_length=2, max_length=6)
    scenario: str = Field(min_length=3, max_length=4000)
    location_entity_id: UUID | None = None
    emotional_context: str | None = Field(default=None, max_length=1000)
    relationship_status: str | None = Field(default=None, max_length=1000)
    timeline: str | None = Field(default=None, max_length=300)
    knowledge: dict[UUID, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _distinct(self) -> "SimulationRequest":
        if len(set(self.participant_ids)) != len(self.participant_ids):
            raise ValueError("participants must be different characters")
        if any(len(text) > 2000 for text in self.knowledge.values()):
            raise ValueError("knowledge entries are limited to 2000 characters")
        return self


class GuardianRequest(RequestModel):
    source_title: str | None = Field(default=None, max_length=200)
    source_text: str | None = Field(default=None, max_length=20000)


class ImageRequest(RequestModel):
    slot: ReferenceSlot
    look_label: str | None = Field(default=None, max_length=120)
    instructions: str | None = Field(default=None, max_length=2000)
    reference_ids: list[UUID] = Field(default_factory=list, max_length=4)


class DevelopResponse(RequestModel):
    generation_id: UUID
    suggestions: list[SuggestionRead]
