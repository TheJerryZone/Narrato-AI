from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import Field, StringConstraints, model_validator

from app.stories.schemas import Line, TextInput, Title

Copy = Annotated[str, StringConstraints(max_length=4000)]
Color = Annotated[str, StringConstraints(pattern="^#[0-9a-fA-F]{6}$")]
Moment = Annotated[int, Field(ge=-(10**12), le=10**12)]


class ArtDirection(TextInput):
    style: Copy = ""
    palette: Copy = ""
    line: Copy = ""
    lighting: Copy = ""
    rendering: Copy = ""
    atmosphere: Copy = ""
    design: Copy = ""
    background: Copy = ""
    composition: Copy = ""
    references: list[UUID] = Field(default_factory=list, max_length=4)


class AppearanceLock(TextInput):
    id: UUID = Field(default_factory=uuid4)
    character_id: UUID
    label: Title
    start: Moment | None = None
    end: Moment | None = None
    rules: Copy = ""
    references: list[UUID] = Field(default_factory=list, max_length=6)


class VisualScene(TextInput):
    id: UUID = Field(default_factory=uuid4)
    title: Title
    section_id: UUID | None = None
    location_id: UUID | None = None
    moment: Moment | None = None
    action: Copy = ""
    transition: Copy = ""


class PanelCharacter(TextInput):
    character_id: UUID
    look_id: UUID | None = None
    position: Copy = ""
    expression: Copy = ""
    gesture: Copy = ""
    costume: Copy = ""


class StoryboardPanel(TextInput):
    id: UUID = Field(default_factory=uuid4)
    scene_id: UUID
    title: Title
    description: Copy = ""
    distance: Copy = "Medium shot"
    angle: Copy = "Eye level"
    background: Copy = ""
    lighting: Copy = ""
    environment: Copy = ""
    dialogue: Copy = ""
    narration: Copy = ""
    effects: Copy = ""
    emotion: Copy = ""
    transition: Copy = ""
    pacing: Copy = ""
    instructions: Copy = ""
    arrangement: Copy = ""
    cast: list[PanelCharacter] = Field(default_factory=list, max_length=30)
    asset_id: UUID | None = None
    references: list[UUID] = Field(default_factory=list, max_length=6)


class ComicLayer(TextInput):
    id: UUID = Field(default_factory=uuid4)
    kind: Literal["frame", "art", "speech", "thought", "caption", "effect", "narration"]
    panel_id: UUID | None = None
    asset_id: UUID | None = None
    text: Line = ""
    x: float = Field(ge=0, le=40000)
    y: float = Field(ge=0, le=40000)
    w: float = Field(ge=1, le=4096)
    h: float = Field(ge=1, le=40000)
    shape: Literal["box", "oval", "slash", "reverse", "diamond", "round"] = "box"
    fill: Color = "#ffffff"
    ink: Color = "#11111b"
    border: int = Field(default=3, ge=0, le=64)
    font: Literal["sans-serif", "serif", "monospace", "cursive", "fantasy"] = (
        "sans-serif"
    )
    size: int = Field(default=32, ge=6, le=512)
    align: Literal["left", "center", "right"] = "center"
    tail: Literal["none", "left", "right", "up", "down"] = "none"
    fit: Literal["cover", "contain", "stretch"] = "cover"
    hidden: bool = False
    locked: bool = False
    bold: bool = False
    italic: bool = False
    rtl: bool = False


class ComicPage(TextInput):
    id: UUID = Field(default_factory=uuid4)
    title: Title
    vertical: bool = False
    width: int = Field(default=1200, ge=240, le=4096)
    height: int = Field(default=1700, ge=240, le=40000)
    gutter: int = Field(default=24, ge=0, le=300)
    start: Color = "#ffffff"
    end: Color = "#ffffff"
    transition: Copy = ""
    layers: list[ComicLayer] = Field(default_factory=list, max_length=300)


class VaultEntry(TextInput):
    asset_id: UUID
    category: Title
    notes: Copy = ""
    character_id: UUID | None = None
    location_id: UUID | None = None
    scene_id: UUID | None = None
    replaces: UUID | None = None


class VisualBoard(TextInput):
    title: Title
    description: Copy = ""
    format: Title = "Manga"
    genre: Copy = ""
    audience: Copy = ""
    language: Title = "English"
    platform: Copy = ""
    layout: Title = "Manga pages"
    direction: ArtDirection = ArtDirection()
    looks: list[AppearanceLock] = Field(default_factory=list, max_length=300)
    scenes: list[VisualScene] = Field(default_factory=list, max_length=500)
    panels: list[StoryboardPanel] = Field(default_factory=list, max_length=1500)
    pages: list[ComicPage] = Field(default_factory=list, max_length=300)
    vault: list[VaultEntry] = Field(default_factory=list, max_length=1500)

    @model_validator(mode="after")
    def links(self) -> "VisualBoard":
        ids = (
            [i.id for i in self.looks]
            + [sc.id for sc in self.scenes]
            + [panel.id for panel in self.panels]
            + [page.id for page in self.pages]
            + [layer.id for p in self.pages for layer in p.layers]
        )
        if (
            len(ids) != len(set(ids))
            or len(self.model_dump_json().encode()) > 6_000_000
        ):
            raise ValueError("Use unique IDs and a board below 6 MB")
        scenes = {x.id for x in self.scenes}
        panels = {p.id for p in self.panels}
        looks = {r.id: r.character_id for r in self.looks}
        if len({a.asset_id for a in self.vault}) != len(self.vault):
            raise ValueError("Duplicate vault entry")
        predecessors = {v.asset_id: v.replaces for v in self.vault}
        visited: set[UUID] = set()
        for a in self.vault:
            path: set[UUID] = set()
            node: UUID | None = a.asset_id
            while node and node not in visited:
                if node in path:
                    raise ValueError("Asset versions cannot form a cycle")
                path.add(node)
                node = predecessors.get(node)
            visited.update(path)
            if a.scene_id and a.scene_id not in scenes:
                raise ValueError("Unknown asset scene")
        for r in self.looks:
            if r.start is not None and r.end is not None and r.start > r.end:
                raise ValueError("Appearance range is reversed")
            for other in self.looks:
                if r.id == other.id or r.character_id != other.character_id:
                    continue
                if r.start is None and r.end is None:
                    if other.start is None and other.end is None:
                        raise ValueError("Choose one default look per character")
                elif other.start is not None or other.end is not None:
                    if not (
                        (
                            r.end is not None
                            and other.start is not None
                            and r.end < other.start
                        )
                        or (
                            other.end is not None
                            and r.start is not None
                            and other.end < r.start
                        )
                    ):
                        raise ValueError("Appearance ranges overlap")
        for panel in self.panels:
            if panel.scene_id not in scenes or len(
                set(c.character_id for c in panel.cast)
            ) != len(panel.cast):
                raise ValueError("Choose a scene and a unique cast")
            for c in panel.cast:
                if c.look_id and looks.get(c.look_id) != c.character_id:
                    raise ValueError("Appearance does not belong to the character")
        for page in self.pages:
            if not page.vertical and (
                page.height > 8192 or page.height * page.width > 16_000_000
            ):
                raise ValueError("Use a vertical episode for large pages")
            for layer in page.layers:
                if (
                    (layer.panel_id and layer.panel_id not in panels)
                    or (layer.kind == "frame" and not layer.panel_id)
                    or (layer.kind == "art" and not layer.asset_id)
                ):
                    raise ValueError("Remove or relink dependent layers first")
                if (
                    layer.x + layer.w > page.width + 0.001
                    or layer.y + layer.h > page.height + 0.001
                ):
                    raise ValueError("Layer extends outside the page")
        return self


class ProjectStart(TextInput):
    board: VisualBoard
    story_id: UUID | None = None
    source_id: UUID | None = None


class Expected(TextInput):
    version: int = Field(ge=1)


class BoardSave(Expected):
    board: VisualBoard
    note: Title = "Edited production"


class VisualCard(Expected):
    id: UUID
    title: str
    format: str
    story_id: UUID | None
    source_id: UUID | None
    archived_at: datetime | None


class ProductionCut(Expected):
    note: str
    created_at: datetime
    author_id: UUID | None


class ProfileInput(TextInput):
    title: Title
    direction: ArtDirection


class StyleRead(ProfileInput):
    id: UUID


class LockRead(Expected):
    panel_id: UUID
    asset_id: UUID


class JobRead(Expected):
    id: UUID
    created_at: datetime
    panel_id: UUID
    status: str
    provider: str
    model: str
    prompt: str
    references: list[UUID]
    settings: dict[str, str]
    attempts: int
    cost: str | None
    error: str | None
    result_id: UUID | None


class IssueRead(Expected):
    id: UUID
    panel_id: UUID | None
    page_id: UUID | None
    evidence: str
    remedy: str
    origin: str
    status: str


class VisualStudio(TextInput):
    project: VisualCard
    board: VisualBoard
    cuts: list[ProductionCut]
    approvals: list[LockRead]
    jobs: list[JobRead]
    findings: list[IssueRead]
    profiles: list[StyleRead]
    approved_sections: list[UUID | None]
    image_model: str | None
    conditioning: bool
    editing: bool
    vision: bool


class VisualDecision(Expected):
    action: Literal[
        "lock",
        "unlock",
        "approve",
        "reject",
        "dismiss",
        "accept",
        "correct",
        "archive",
        "reopen",
        "flag",
    ]
    target: UUID | None = None
    note: Copy = ""


class FrameInput(Expected):
    panel_id: UUID
    prompt: Copy = ""
    mode: Literal["generate", "edit"] = "generate"
    aspect: Literal["1:1", "3:2", "2:3", "16:9", "9:16", "4:3", "3:4"] = "3:2"


class ExportRecord(Expected):
    target: Title
    profile: Title
    status: Literal["completed", "failed"]
    size: int | None = Field(default=None, ge=0, le=2**31 - 1)


class DirectionRequest(Expected):
    task: Literal[
        "adapt",
        "ask",
        "pacing",
        "guardian",
        "inspect",
        "composition",
        "description",
        "lettering",
    ]
    section_id: UUID | None = None
    panel_id: UUID | None = None
    page_id: UUID | None = None
    question: Copy = ""
    count: int = Field(default=6, ge=1, le=16)


class DirectionReply(TextInput):
    advice: str
    scenes: list[VisualScene] = Field(default_factory=list)
    panels: list[StoryboardPanel] = Field(default_factory=list)
    inspected: list[UUID] = Field(default_factory=list)
