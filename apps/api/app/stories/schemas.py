from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import ConfigDict, Field, StringConstraints, model_validator

from app.schemas.common import RequestModel

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)
]
Line = Annotated[str, StringConstraints(max_length=6000)]
Kind = Literal["brief", "beat", "plot", "chapter", "scene", "timeline", "ending"]


class TextInput(RequestModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    @model_validator(mode="after")
    def text_only(self) -> "TextInput":
        if any(isinstance(v, str) and "\x00" in v for v in vars(self).values()):
            raise ValueError("Text cannot contain null bytes")
        return self


class StorySettings(TextInput):
    format: Title = "Novel"
    language: Title = "English"
    structure: Title = "Custom"
    configuration: Title = "Standalone"
    genre: Line = ""
    subgenre: Line = ""
    subtitle: Line = ""
    logline: Line = ""
    tone: Line = ""
    audience: Line = ""
    theme: Line = ""
    experience: Line = ""
    inspiration: Line = ""
    originality: Line = ""
    idea: Line = ""
    relationship_id: UUID | None = None
    context_tokens: int = Field(default=8000, ge=2000, le=24000)


class Section(TextInput):
    id: UUID = Field(default_factory=uuid4)
    kind: Kind
    title: Title
    style: Line = ""
    body: str = Field(default="", max_length=500000)
    settings: StorySettings | None = None
    parent_id: UUID | None = None
    characters: list[UUID] = Field(default_factory=list, max_length=100)
    events: list[UUID] = Field(default_factory=list, max_length=100)
    locations: list[UUID] = Field(default_factory=list, max_length=100)
    links: list[UUID] = Field(default_factory=list, max_length=150)
    timeline_id: UUID | None = None
    moment: int | None = Field(default=None, ge=-(10**12), le=10**12)
    time: Line = ""
    perspective: Line = ""
    description: Line = ""
    objective: Line = ""
    conflict: Line = ""
    emotion: Line = ""
    opening: Line = ""
    turns: Line = ""
    resolution: Line = ""
    consequences: Line = ""
    dialogue: Line = ""
    actions: Line = ""
    revelations: Line = ""
    continuity: Line = ""
    intentional: Line = ""

    @model_validator(mode="after")
    def valid(self) -> "Section":
        if (self.kind == "brief") != (self.settings is not None):
            raise ValueError("Only the story brief must contain story settings")
        if self.parent_id and self.kind not in ("scene", "chapter", "plot"):
            raise ValueError("Invalid parent")
        if any(
            len(x) != len(set(x))
            for x in (self.characters, self.events, self.locations, self.links)
        ):
            raise ValueError("Duplicate links")
        return self


class Manuscript(RequestModel):
    items: list[Section] = Field(min_length=1, max_length=5000)


class Target(TextInput):
    branch_id: UUID
    expected_version: int = Field(ge=1)
    item_id: UUID | None = None


class Change(Target):
    action: Literal[
        "save",
        "remove",
        "order",
        "checkpoint",
        "restore",
        "fork",
        "merge",
        "promote",
        "abandon",
        "reopen",
        "approve",
        "comment",
        "suggest",
        "accept",
        "reject",
        "resolve",
        "finding",
    ]
    note: Line = ""
    item: Section | None = None
    order: list[UUID] | None = Field(default=None, max_length=5000)
    source_id: UUID | None = None
    decision: Literal["accepted", "dismissed", "resolved", "intentional"] | None = None


class Card(RequestModel):
    id: UUID
    title: str
    format: str
    updated_at: datetime


class Branch(RequestModel):
    id: UUID
    name: str
    official: bool
    abandoned: bool
    fork_id: UUID | None
    version: int


class Revision(RequestModel):
    id: UUID
    version: int
    author: str
    note: str
    changed: list[str]
    created_at: datetime


class Stamp(RequestModel):
    branch_id: UUID
    version: int
    revision: Revision | None = None


class Annotation(RequestModel):
    id: UUID
    author: str
    item_id: UUID | None
    version: int
    created_at: datetime
    type: Literal["comment", "approval", "suggestion", "finding"]
    body: str
    status: str
    proposal: list[Section] = Field(default_factory=list)
    area: str = ""
    severity: str = ""
    solution: str = ""
    evidence: list[dict[str, str]] = Field(default_factory=list)


class Studio(Manuscript):
    branches: list[Branch]
    head: Revision
    branch_id: UUID
    history: list[Revision]
    notes: list[Annotation]


class WritingRequest(Target):
    task: Literal[
        "concept",
        "synopsis",
        "blueprint",
        "beat",
        "plot",
        "connect",
        "chapter",
        "scene",
        "dialogue",
        "voice",
        "rewrite",
        "continue",
        "question",
        "guardian",
        "alternative",
        "ending",
        "impact",
    ]
    direction: Line = ""
    style: Line = ""
    selection: str = Field(default="", max_length=16000)
    start: int = Field(default=0, ge=0)


class Answer(RequestModel):
    text: str
    sources: list[dict[str, str]]
    session_id: UUID | None = None
