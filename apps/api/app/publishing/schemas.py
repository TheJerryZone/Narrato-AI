from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, StringConstraints, field_validator

from app.stories.schemas import TextInput

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)
]
Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
Kind = Literal[
    "novel",
    "manga",
    "manhwa",
    "manhua",
    "comic",
    "webtoon",
    "motion_comic",
    "animation",
]
Status = Literal["draft", "published", "archived"]
Visibility = Literal["private", "unlisted", "public", "invite"]
Access = Literal["free", "paid"]
Rating = Literal["all", "teen", "mature"]
Direction = Literal["ltr", "rtl"]


class Link(TextInput):
    label: Name
    url: str = Field(max_length=400, pattern=r"^https?://[^\s<>\"]+$")


class ProfileInput(TextInput):
    handle: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,38}[a-z0-9]$")
    name: Name
    bio: str = Field(default="", max_length=2000)
    links: list[Link] = Field(default_factory=list, max_length=8)


class SeriesInput(TextInput):
    title: Name
    description: str = Field(default="", max_length=2000)


class SeriesRead(SeriesInput):
    id: UUID


class PublicationInput(TextInput):
    title: Name
    kind: Kind = "novel"
    description: str = Field(default="", max_length=4000)
    author: Name
    genre: Short = ""
    tags: list[Short] = Field(default_factory=list, max_length=12)
    language: Short = "English"
    age_rating: Rating = "all"
    direction: Direction = "ltr"
    series_id: UUID | None = None
    series_position: int = Field(default=1, ge=1, le=9999)
    comments_open: bool = True
    featured: bool = False

    @field_validator("tags")
    @classmethod
    def tidy(cls, tags: list[str]) -> list[str]:
        return list(dict.fromkeys(t.strip().lower() for t in tags if t.strip()))


class PublicationEdit(PublicationInput):
    version: int = Field(ge=1)
    # Readers see changes to a published work at once.
    confirm: bool = False


class Release(TextInput):
    version: int = Field(ge=1)
    action: Literal["publish", "unpublish", "archive", "reopen"]
    visibility: Visibility = "public"
    access: Access = "free"
    release_at: AwareDatetime | None = None


class PublicationCard(TextInput):
    id: UUID
    universe_id: UUID
    slug: str
    version: int
    kind: Kind
    title: str
    status: Status
    visibility: Visibility
    release_at: datetime | None
    has_cover: bool
    blocked: bool
    chapters: int
    updated_at: datetime


class ChapterInput(TextInput):
    title: Name
    number: Short = ""
    part: int | None = Field(default=None, ge=1, le=999)
    part_title: Short = ""


class ChapterRelease(TextInput):
    action: Literal["publish", "unpublish"]
    version_id: UUID | None = None
    access: Access = "free"
    release_at: AwareDatetime | None = None
    # Required when a different version is already live.
    replace: bool = False


class VersionRead(TextInput):
    id: UUID
    version: int
    status: str
    kind: str
    note: str
    pages: int
    words: int
    audio: bool
    story_id: UUID | None
    visual_id: UUID | None
    animation_id: UUID | None
    audio_id: UUID | None
    created_at: datetime


class ChapterRead(ChapterInput):
    id: UUID
    position: int
    status: Status
    release_at: datetime | None
    access: Access
    live_id: UUID | None
    versions: list[VersionRead]


class Invite(TextInput):
    email: str = Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+$")
    source: Literal["invite", "grant"] = "invite"


class InviteRead(Invite):
    id: UUID


class PublicationRead(PublicationInput):
    card: PublicationCard
    access: Access
    chapters: list[ChapterRead]
    invites: list[InviteRead]
    series: list[SeriesRead]


class Order(TextInput):
    chapters: list[UUID] = Field(max_length=2000)


class StorySource(TextInput):
    story_id: UUID
    # Story chapters or scenes. Each becomes one publication chapter.
    sections: list[UUID] = Field(min_length=1, max_length=500)
    chapter_id: UUID | None = None
    note: str = Field(default="", max_length=200)


class PagesSource(TextInput):
    visual_id: UUID | None = None
    vertical: bool = False
    count: int = Field(ge=1, le=300)
    note: str = Field(default="", max_length=200)


class VideoSource(TextInput):
    animation_id: UUID
    render_id: UUID
    note: str = Field(default="", max_length=200)


class AudioSource(TextInput):
    audio_id: UUID


class Overview(TextInput):
    publications: list[PublicationCard]
    profile: ProfileInput | None
    followers: int
    open_reports: int


class CommentRead(TextInput):
    id: UUID
    publication_id: UUID
    chapter_id: UUID | None
    name: str
    body: str
    mine: bool = False
    hidden: bool = False
    created_at: datetime


class ReportRead(TextInput):
    id: UUID
    publication: str
    reason: str
    detail: str
    comment: CommentRead | None
    created_at: datetime


class DayCount(TextInput):
    day: str
    views: int
    readers: int
    followers: int


class ChapterStats(TextInput):
    id: UUID
    title: str
    views: int
    readers: int
    completed: int


class WorkStats(TextInput):
    id: UUID
    title: str
    views: int
    readers: int
    completed: int
    likes: int
    comments: int
    chapters: list[ChapterStats]


class Analytics(TextInput):
    days: list[DayCount]
    works: list[WorkStats]
    followers: int


class Creator(TextInput):
    handle: str
    name: str
    has_picture: bool


class Work(TextInput):
    slug: str
    kind: Kind
    title: str
    description: str
    author: str
    genre: str
    tags: list[str]
    language: str
    age_rating: Rating
    has_cover: bool
    released_at: datetime | None
    chapters: int
    # Distinct readers over the last seven days, from recorded views.
    recent_readers: int = 0
    creator: Creator | None


class Named(TextInput):
    name: str
    works: int


class Discover(TextInput):
    recent: list[Work]
    trending: list[Work]
    featured: list[Work]
    recommended: list[Work]
    genres: list[Named]
    creators: list[Creator]


class CreatorPage(TextInput):
    creator: Creator
    bio: str
    links: list[Link]
    followers: int
    following: bool
    works: list[Work]
    series: list["SeriesShelf"]


class SeriesShelf(TextInput):
    title: str
    description: str
    works: list[Work]


class ChapterCard(TextInput):
    id: UUID
    number: str
    title: str
    part: int | None
    part_title: str
    released_at: datetime | None
    locked: bool
    live: bool
    progress: float
    completed: bool


class WorkPage(TextInput):
    work: Work
    direction: Direction
    team: bool
    live: bool
    # Mature work stays closed until the reader opts in.
    gated: bool
    signed_in: bool
    comments_open: bool
    likes: int
    liked: bool
    saved: bool
    following: bool
    chapters: list[ChapterCard]
    resume: UUID | None
    series: SeriesShelf | None


class Block(TextInput):
    kind: Literal["text", "break"]
    text: str


class Page(TextInput):
    width: int
    height: int


class ReadChapter(TextInput):
    work: str
    kind: Kind
    direction: Direction
    chapter: ChapterCard
    version_id: UUID | None
    format: Literal["text", "pages", "video"] | None
    vertical: bool = False
    blocks: list[Block] = Field(default_factory=list)
    pages: list[Page] = Field(default_factory=list)
    has_audio: bool = False
    bookmarks: list["BookmarkRead"] = Field(default_factory=list)
    chapters: list[ChapterCard]


class BookmarkRead(TextInput):
    id: UUID
    position: float


class Progress(TextInput):
    position: float = Field(ge=0, le=1)


class SaveInput(TextInput):
    chapter_id: UUID | None = None
    position: float = Field(default=0, ge=0, le=1)


class CommentInput(TextInput):
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    chapter_id: UUID | None = None


class ReportInput(TextInput):
    reason: Literal["spam", "harassment", "sexual", "violence", "copyright", "other"]
    detail: str = Field(default="", max_length=1000)
    comment_id: UUID | None = None


class ReaderInput(TextInput):
    name: Short = Field(min_length=1)
    keep_history: bool = True
    show_mature: bool = False


class LibraryItem(TextInput):
    work: Work
    chapter_id: UUID | None
    chapter: str
    position: float
    completed: bool
    bookmark_id: UUID | None = None
    at: datetime


class Library(TextInput):
    reader: ReaderInput
    history: list[LibraryItem]
    bookmarks: list[LibraryItem]
    following: list[Creator]
