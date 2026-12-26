"""Validated structure for every section of a character profile."""

from typing import Annotated, Any, Literal, get_args

from pydantic import Field, StringConstraints

from app.universe.entity_types import AttributesModel, LongText, ShortText

Phrase = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)
]
PhraseList = list[Phrase]

Nature = Literal[
    "realistic", "fictional", "supernatural", "robotic", "extraterrestrial", "hybrid"
]
CharacterType = Literal[
    "protagonist",
    "antagonist",
    "supporting",
    "side",
    "background",
    "villain",
    "antihero",
    "mentor",
    "companion",
    "love_interest",
    "rival",
    "historical_figure",
    "mythological",
    "creature",
    "custom",
]
ArtStyle = Literal[
    "anime",
    "manga",
    "realistic",
    "cinematic",
    "3d_animation",
    "comic_book",
    "fantasy_illustration",
    "science_fiction",
    "stylized_original",
]


class IdentitySection(AttributesModel):
    character_type: CharacterType | None = None
    custom_type: ShortText | None = None
    nature: Nature | None = None
    alternative_names: PhraseList | None = None
    titles: PhraseList | None = None
    age: ShortText | None = None
    apparent_age: ShortText | None = None
    gender_identity: ShortText | None = None
    species_note: ShortText | None = None
    origin: LongText | None = None
    occupation: ShortText | None = None


class PersonalitySection(AttributesModel):
    core_personality: LongText | None = None
    strengths: PhraseList | None = None
    weaknesses: PhraseList | None = None
    fears: PhraseList | None = None
    desires: PhraseList | None = None
    ambitions: PhraseList | None = None
    insecurities: PhraseList | None = None
    habits: PhraseList | None = None
    emotional_triggers: PhraseList | None = None
    beliefs: PhraseList | None = None
    moral_values: PhraseList | None = None
    contradictions: PhraseList | None = None
    secrets: PhraseList | None = None


class Dimension(AttributesModel):
    level: int | None = Field(default=None, ge=0, le=100)
    expression: Phrase | None = None
    under_pressure: Phrase | None = None


class DimensionsSection(AttributesModel):
    emotional_intelligence: Dimension | None = None
    confidence: Dimension | None = None
    empathy: Dimension | None = None
    aggression: Dimension | None = None
    patience: Dimension | None = None
    trust: Dimension | None = None
    ambition: Dimension | None = None
    self_control: Dimension | None = None
    social_behaviour: Dimension | None = None
    risk_tolerance: Dimension | None = None
    moral_flexibility: Dimension | None = None


class PsychologySection(AttributesModel):
    childhood_experiences: LongText | None = None
    traumatic_experiences: LongText | None = None
    emotional_wounds: PhraseList | None = None
    attachment_patterns: LongText | None = None
    internal_conflicts: PhraseList | None = None
    external_conflicts: PhraseList | None = None
    motivations: PhraseList | None = None
    personal_philosophy: LongText | None = None


class PurposeSection(AttributesModel):
    narrative_purpose: LongText | None = None
    central_motivation: LongText | None = None
    personal_goal: LongText | None = None
    long_term_ambition: LongText | None = None
    main_obstacle: LongText | None = None
    character_flaw: LongText | None = None
    stands_to_lose: LongText | None = None
    must_learn: LongText | None = None


class AppearanceSection(AttributesModel):
    face: LongText | None = None
    eyes: ShortText | None = None
    hair: ShortText | None = None
    skin: ShortText | None = None
    body_type: ShortText | None = None
    height: ShortText | None = None
    clothing: LongText | None = None
    accessories: PhraseList | None = None
    distinctive_features: PhraseList | None = None
    scars_and_markings: PhraseList | None = None
    expressions: PhraseList | None = None
    posture: ShortText | None = None
    aesthetic: LongText | None = None
    art_style: ArtStyle | None = None
    art_direction: LongText | None = None


class VoiceSection(AttributesModel):
    communication_style: LongText | None = None
    vocabulary: LongText | None = None
    sentence_structure: LongText | None = None
    rhythm: ShortText | None = None
    formality: ShortText | None = None
    humour: ShortText | None = None
    emotional_expression: LongText | None = None
    favourite_expressions: PhraseList | None = None
    verbal_habits: PhraseList | None = None
    dialogue_restrictions: PhraseList | None = None


SectionKey = Literal[
    "identity",
    "personality",
    "dimensions",
    "psychology",
    "purpose",
    "appearance",
    "voice",
]
SECTION_KEYS: tuple[SectionKey, ...] = get_args(SectionKey)
SECTION_MODELS: dict[str, type[AttributesModel]] = {
    "identity": IdentitySection,
    "personality": PersonalitySection,
    "dimensions": DimensionsSection,
    "psychology": PsychologySection,
    "purpose": PurposeSection,
    "appearance": AppearanceSection,
    "voice": VoiceSection,
}


def dump_section(section: AttributesModel) -> dict[str, Any]:
    return section.model_dump(mode="json", exclude_none=True)
