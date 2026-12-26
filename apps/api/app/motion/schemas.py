from datetime import datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from app.stories.schemas import TextInput, Title
from app.visual.schemas import ArtDirection, Color, Copy

Ms = int
TrackKind = Literal[
    "video", "image", "character", "background", "effect", "dialogue", "sound", "music"
]
EffectKind = Literal[
    "speed_lines",
    "motion_blur",
    "impact",
    "energy",
    "glow",
    "smoke",
    "dust",
    "sparks",
    "lightning",
    "fire",
    "rain",
    "wind",
    "particles",
    "light",
    "shake",
]


class Keyframe(TextInput):
    at: Ms = Field(ge=0, le=600000)
    x: float = Field(default=0, ge=-4, le=4)
    y: float = Field(default=0, ge=-4, le=4)
    scale: float = Field(default=1, ge=0.05, le=8)
    rotation: float = Field(default=0, ge=-360, le=360)
    opacity: float = Field(default=1, ge=0, le=1)
    ease: Literal["linear", "in", "out", "in_out", "hold"] = "in_out"


class Cutout(TextInput):
    """Soft ellipse of the artwork, in fractions of its width and height."""

    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    w: float = Field(gt=0, le=1)
    h: float = Field(gt=0, le=1)
    feather: float = Field(default=0.3, ge=0, le=1)


class Clip(TextInput):
    id: UUID = Field(default_factory=uuid4)
    title: Title
    shot_id: UUID | None = None
    asset_id: UUID | None = None
    character_id: UUID | None = None
    effect: EffectKind | None = None
    text: Copy = ""
    start: Ms = Field(ge=0, le=600000)
    length: Ms = Field(ge=40, le=600000)
    offset: Ms = Field(default=0, ge=0, le=3600000)
    depth: float = Field(default=1, ge=0, le=2)
    intensity: float = Field(default=0.5, ge=0, le=1)
    volume: float = Field(default=1, ge=0, le=2)
    color: Color = "#ffffff"
    cutout: Cutout | None = None
    fade_in: Ms = Field(default=0, ge=0, le=10000)
    fade_out: Ms = Field(default=0, ge=0, le=10000)
    keys: list[Keyframe] = Field(default_factory=list, max_length=120)

    @model_validator(mode="after")
    def ordered(self) -> "Clip":
        times = [k.at for k in self.keys]
        if times != sorted(set(times)) or any(t > self.length for t in times):
            raise ValueError("Keyframes must be unique, ordered and inside the clip")
        if self.fade_in + self.fade_out > self.length:
            raise ValueError("Fades must fit inside the clip")
        return self


class Track(TextInput):
    id: UUID = Field(default_factory=uuid4)
    title: Title
    kind: TrackKind
    hidden: bool = False
    locked: bool = False
    clips: list[Clip] = Field(default_factory=list, max_length=300)


class Shot(TextInput):
    id: UUID = Field(default_factory=uuid4)
    title: Title
    scene: Title = "Scene 01"
    panel_id: UUID | None = None
    action: Copy = ""
    expression: Copy = ""
    environment: Copy = ""
    dialogue: Copy = ""
    framing: Copy = "Medium shot"
    camera: Copy = "Static"
    transition: Literal["cut", "fade", "flash", "wipe"] = "cut"
    duration: Ms = Field(default=3000, ge=40, le=120000)
    characters: list[UUID] = Field(default_factory=list, max_length=30)


class Reel(TextInput):
    title: Title
    description: Copy = ""
    technique: Title
    style_mode: Literal[
        "manga", "color_manga", "manhwa", "manhua", "anime", "western", "custom"
    ] = "manga"
    direction: ArtDirection = Field(default_factory=ArtDirection)
    width: int = Field(default=1280, ge=240, le=1920, multiple_of=2)
    height: int = Field(default=720, ge=240, le=1920, multiple_of=2)
    fps: Literal[12, 24, 25, 30] = 24
    background: Color = "#05060a"
    shots: list[Shot] = Field(default_factory=list, max_length=300)
    camera: list[Keyframe] = Field(default_factory=list, max_length=600)
    tracks: list[Track] = Field(default_factory=list, max_length=40)

    @model_validator(mode="after")
    def consistent(self) -> "Reel":
        ids = [
            *(x.id for x in self.shots),
            *(t.id for t in self.tracks),
            *(c.id for t in self.tracks for c in t.clips),
        ]
        if len(ids) != len(set(ids)):
            raise ValueError("Shot, track and clip IDs must be unique")
        shots = {x.id for x in self.shots}
        times = [k.at for k in self.camera]
        if times != sorted(set(times)):
            raise ValueError("Camera keyframes must be unique and ordered")
        for track in self.tracks:
            for clip in track.clips:
                if clip.shot_id and clip.shot_id not in shots:
                    raise ValueError("Clip refers to a missing shot")
                if (track.kind == "effect") != (clip.effect is not None):
                    raise ValueError("Effects belong on effect tracks")
                if track.kind not in ("effect", "dialogue") and not clip.asset_id:
                    raise ValueError("Media clips need an asset")
                if clip.start + clip.length > 600000:
                    raise ValueError("Timelines are limited to ten minutes")
        if len(self.model_dump_json()) > 4_000_000:
            raise ValueError("Animation project is too large")
        return self


class ReelStart(TextInput):
    reel: Reel
    visual_project_id: UUID | None = None
    story_id: UUID | None = None


class Expected(TextInput):
    version: int = Field(ge=1)


class ReelSave(Expected):
    reel: Reel
    note: Title = "Edited animation"


class ReelCard(Expected):
    id: UUID
    title: str
    technique: str
    visual_project_id: UUID | None
    story_id: UUID | None
    source_id: UUID | None
    archived_at: datetime | None
    updated_at: datetime


class ReelCut(Expected):
    note: str
    author_id: UUID | None
    created_at: datetime


class MotionTakeRead(Expected):
    id: UUID
    kind: str
    shot_id: UUID | None
    status: str
    provider: str
    model: str
    prompt: str
    settings: dict[str, Any]
    attempts: int
    error: str | None
    cost: str | None
    result_id: UUID | None
    created_at: datetime


class RenderRead(Expected):
    id: UUID
    status: str
    settings: dict[str, Any]
    progress: int
    attempts: int
    error: str | None
    size: int | None
    created_at: datetime


class MotionFindingRead(Expected):
    id: UUID
    shot_id: UUID | None
    clip_id: UUID | None
    at_ms: int | None
    evidence: str
    remedy: str
    origin: str
    status: str


class FindingInput(Expected):
    shot_id: UUID | None = None
    clip_id: UUID | None = None
    at_ms: Ms | None = Field(default=None, ge=0, le=600000)
    evidence: Copy = Field(min_length=1)
    remedy: Copy = "Review against the approved reference"


class MotionDecision(Expected):
    action: Literal["dismiss", "accept", "correct", "archive", "reopen"]
    target: UUID | None = None


class SheetView(TextInput):
    view: Literal[
        "front",
        "side",
        "three_quarter",
        "back",
        "expression",
        "action",
        "outfit",
        "transformation",
    ]
    label: Title
    reference_id: UUID


class ModelSheet(TextInput):
    notes: Copy = ""
    views: list[SheetView] = Field(default_factory=list, max_length=60)


class MotionPreset(TextInput):
    id: UUID = Field(default_factory=uuid4)
    title: Title
    movement: Literal[
        "idle",
        "walking",
        "running",
        "jumping",
        "fighting",
        "turning",
        "talking",
        "laughing",
        "crying",
        "shouting",
        "reaction",
        "custom",
    ]
    start_pose: Copy = ""
    end_pose: Copy = ""
    expression: Copy = ""
    body: Copy = ""
    intensity: float = Field(default=0.5, ge=0, le=1)
    duration: Ms = Field(default=2000, ge=40, le=120000)
    keys: list[Keyframe] = Field(default_factory=list, max_length=120)


class MotionProfileInput(TextInput):
    character_id: UUID
    title: Title
    model_sheet: ModelSheet = Field(default_factory=ModelSheet)
    motions: list[MotionPreset] = Field(default_factory=list, max_length=60)


class MotionProfileRead(MotionProfileInput):
    id: UUID


class MotionStudio(TextInput):
    project: ReelCard
    reel: Reel
    cuts: list[ReelCut]
    generations: list[MotionTakeRead]
    renders: list[RenderRead]
    findings: list[MotionFindingRead]
    profiles: list[MotionProfileRead]


class GenerationInput(Expected):
    kind: Literal["image", "video"]
    shot_id: UUID | None = None
    prompt: str = Field(default="", max_length=8000)
    avoid: Copy = ""
    start_id: UUID | None = None
    end_id: UUID | None = None
    references: list[UUID] = Field(default_factory=list, max_length=6)
    seconds: int = Field(default=5, ge=1, le=60)
    resolution: str = Field(default="720p", max_length=10)
    aspect: str = Field(default="16:9", max_length=10)
    intensity: float = Field(default=0.5, ge=0, le=1)


class GenerationBrief(TextInput):
    style: str
    prompt: str
    avoid: str
    references: list[UUID]


class GenerationDecision(TextInput):
    approve: bool


class RenderInput(Expected):
    kind: Literal["mp4", "gif"] = "mp4"
    height: Literal[360, 480, 720, 1080] = 720
    quality: Literal["draft", "standard", "high"] = "standard"
    start: Ms = Field(default=0, ge=0, le=600000)
    end: Ms | None = Field(default=None, ge=40, le=600000)


class StyleModeRead(TextInput):
    key: str
    label: str
    medium: str
    line: str
    color: str
    figures: str
    backgrounds: str
    composition: str
    motion: str
    avoid: str


class ProviderRead(TextInput):
    kind: Literal["image", "video", "planning", "inspection", "render", "voice"]
    provider: str | None
    model: str | None
    configured: bool
    capabilities: dict[str, Any]
    last_error: str | None = None


class ApprovedReference(TextInput):
    id: UUID
    character_id: UUID
    asset_id: UUID
    slot: str
    look_label: str | None


class MotionTools(TextInput):
    references: list[ApprovedReference]
    styles: list[StyleModeRead]
    providers: list[ProviderRead]


class PlanInput(Expected):
    task: Literal["adapt", "action", "performance", "camera"]
    section_id: UUID | None = None
    page_id: UUID | None = None
    shot_id: UUID | None = None
    characters: list[UUID] = Field(default_factory=list, max_length=12)
    question: Copy = ""
    count: int = Field(default=6, ge=1, le=16)


class PlannedShot(TextInput):
    shot: Shot
    effects: list[EffectKind]


class PlanReply(TextInput):
    advice: str
    shots: list[PlannedShot]


class InspectInput(Expected):
    clip_id: UUID | None = None
    generation_id: UUID | None = None


class InspectReply(TextInput):
    advice: str
    findings: int
    inspected_ms: list[int]
