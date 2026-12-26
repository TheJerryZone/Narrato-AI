"""Scene audio. Approved recordings, effects and music are universe assets."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.architect import universe_fk_constraint
from app.models.story import Attributed


class AudioProject(Attributed, Base):
    __tablename__ = "audio_projects"
    __table_args__ = (
        universe_fk_constraint(),
        Index("ix_audio_shelf", "universe_id", "updated_at"),
    )
    organization_id: Mapped[UUID]
    universe_id: Mapped[UUID]
    title: Mapped[str]
    version: Mapped[int]
    story_id: Mapped[UUID | None] = mapped_column(ForeignKey("stories.id"))
    source_id: Mapped[UUID | None] = mapped_column(ForeignKey("story_versions.id"))
    section_id: Mapped[UUID | None]
    animation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("animation_projects.id", ondelete="SET NULL")
    )
    # Tracks this project added to the animation, so sending again replaces them.
    animation_tracks: Mapped[list[str]] = mapped_column(JSONB, default=list)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AudioEntry(Attributed):
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("audio_projects.id", ondelete="CASCADE"), index=True
    )


class AudioTimeline(AudioEntry, Base):
    __tablename__ = "audio_timelines"
    __table_args__ = (UniqueConstraint("project_id", "version"),)
    version: Mapped[int]
    note: Mapped[str]
    mix: Mapped[dict[str, Any]] = mapped_column(JSONB)


class AudioAssetLink(AudioEntry, Base):
    __tablename__ = "audio_asset_links"
    __table_args__ = (UniqueConstraint("project_id", "asset_id"),)
    asset_id: Mapped[UUID] = mapped_column(
        ForeignKey("universe_assets.id", ondelete="CASCADE"), index=True
    )


class CharacterVoiceProfile(Attributed, Base):
    """One voice per character and universe. No character means the narrator."""

    __tablename__ = "character_voice_profiles"
    __table_args__ = (
        universe_fk_constraint(),
        UniqueConstraint(
            "universe_id",
            "character_id",
            name="uq_voice_profile_speaker",
            postgresql_nulls_not_distinct=True,
        ),
    )
    organization_id: Mapped[UUID]
    universe_id: Mapped[UUID]
    character_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("universe_entities.id", ondelete="CASCADE")
    )
    provider: Mapped[str]
    voice: Mapped[str]
    voice_name: Mapped[str]
    language: Mapped[str]
    delivery: Mapped[str]
    pace: Mapped[str]
    pitch: Mapped[str]


class DialogueLine(AudioEntry, Base):
    __tablename__ = "dialogue_lines"
    position: Mapped[int]
    revision: Mapped[int] = mapped_column(default=1)
    section_id: Mapped[UUID | None]
    speaker: Mapped[str]
    narrator: Mapped[bool]
    character_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("universe_entities.id", ondelete="SET NULL")
    )
    text: Mapped[str]
    delivery: Mapped[str]
    recording_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("voice_recordings.id", ondelete="SET NULL", use_alter=True)
    )


class VoiceRecording(Attributed, Base):
    """A generation request and its result. Without a line it is a voice preview."""

    __tablename__ = "voice_recordings"
    __table_args__ = (
        universe_fk_constraint(),
        Index("ix_voice_queue", "status", "created_at"),
    )
    organization_id: Mapped[UUID]
    universe_id: Mapped[UUID]
    line_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("dialogue_lines.id", ondelete="CASCADE"), index=True
    )
    character_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("universe_entities.id", ondelete="SET NULL")
    )
    status: Mapped[str]
    provider: Mapped[str]
    model: Mapped[str]
    voice: Mapped[str]
    text: Mapped[str]
    style: Mapped[str]
    attempts: Mapped[int] = mapped_column(default=0)
    run_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None]
    usage: Mapped[str | None]
    duration_ms: Mapped[int | None]
    processing_ms: Mapped[int | None]
    asset_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("universe_assets.id", ondelete="SET NULL")
    )
    decided_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
