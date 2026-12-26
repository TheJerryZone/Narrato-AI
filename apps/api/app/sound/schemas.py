from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.motion.schemas import Clip, Expected, Track
from app.stories.schemas import TextInput, Title

Delivery = str
Pace = Literal["slow", "natural", "fast"]
Pitch = Literal["low", "natural", "high"]


class SoundClip(Clip):
    line_id: UUID | None = None


class SoundTrack(Track):
    kind: Literal["dialogue", "sound", "music"]
    clips: list[SoundClip] = Field(default_factory=list, max_length=300)  # type: ignore[assignment]


class Mix(TextInput):
    tracks: list[SoundTrack] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def consistent(self) -> "Mix":
        clips = [c for t in self.tracks for c in t.clips]
        ids = [*(t.id for t in self.tracks), *(c.id for c in clips)]
        if len(ids) != len(set(ids)):
            raise ValueError("Track and clip IDs must be unique")
        for c in clips:
            if not c.asset_id:
                raise ValueError("Every clip needs an audio file")
            if c.start + c.length > 600000:
                raise ValueError("Timelines are limited to ten minutes")
        if len(clips) > 600:
            raise ValueError("Timelines are limited to 600 clips")
        return self


class SoundStart(TextInput):
    title: Title
    story_id: UUID | None = None
    section_id: UUID | None = None
    narration: bool = True


class SoundCard(Expected):
    id: UUID
    title: str
    story_id: UUID | None
    source_id: UUID | None
    section_id: UUID | None
    animation_id: UUID | None
    archived_at: datetime | None
    updated_at: datetime


class VoiceRead(TextInput):
    id: str
    name: str
    language: str
    accent: str
    gender: str
    pitch: str
    description: str


class VoiceProfileInput(TextInput):
    character_id: UUID | None = None
    voice: str = Field(min_length=1, max_length=120, pattern=r"^[\w.-]+$")
    voice_name: Title
    language: str = Field(default="en-US", min_length=2, max_length=20)
    delivery: Delivery = Field(default="", max_length=200)
    pace: Pace = "natural"
    pitch: Pitch = "natural"


class VoiceProfileRead(VoiceProfileInput):
    id: UUID
    provider: str


class RecordingRead(TextInput):
    id: UUID
    line_id: UUID | None
    character_id: UUID | None
    status: str
    provider: str
    model: str
    voice: str
    text: str
    style: str
    attempts: int
    run_after: datetime | None
    error: str | None
    usage: str | None
    duration_ms: int | None
    processing_ms: int | None
    asset_id: UUID | None
    created_at: datetime


class LineInput(TextInput):
    speaker: str = Field(default="", max_length=160)
    narrator: bool = False
    character_id: UUID | None = None
    text: str = Field(min_length=1, max_length=3000)
    delivery: Delivery = Field(default="", max_length=200)

    @model_validator(mode="after")
    def one_speaker(self) -> "LineInput":
        if self.narrator and self.character_id:
            raise ValueError("A line is spoken by the narrator or a character")
        if not self.text.strip():
            raise ValueError("Write the line first")
        return self


class LineEdit(LineInput):
    revision: int = Field(ge=1)


class LineRead(LineInput):
    id: UUID
    revision: int
    section_id: UUID | None
    recording_id: UUID | None
    recordings: list[RecordingRead]


class LineImport(TextInput):
    section_id: UUID
    narration: bool = True


class LineOrder(TextInput):
    lines: list[UUID] = Field(max_length=400)


class SpeakInput(TextInput):
    lines: list[UUID] = Field(min_length=1, max_length=60)


class PreviewInput(TextInput):
    character_id: UUID | None = None
    text: str = Field(min_length=1, max_length=300)


class RecordingDecision(TextInput):
    approve: bool


class MixSave(Expected):
    mix: Mix
    note: Title = "Edited timeline"


class SoundCut(Expected):
    note: str
    created_at: datetime


class SpeechState(TextInput):
    configured: bool
    provider: str | None
    model: str | None
    last_error: str | None


class SoundStudio(TextInput):
    project: SoundCard
    mix: Mix
    lines: list[LineRead]
    cuts: list[SoundCut]
    profiles: list[VoiceProfileRead]
    previews: list[RecordingRead]
    speech: SpeechState


class EffectRead(TextInput):
    key: str
    title: str
    asset_id: UUID | None


class Attach(Expected):
    animation_id: UUID
    animation_version: int = Field(ge=1)
    shot_id: UUID | None = None
    captions: bool = False


class Attached(TextInput):
    animation_id: UUID
    animation_version: int
    clips: int


class SoundDecision(TextInput):
    action: Literal["archive", "reopen"]


