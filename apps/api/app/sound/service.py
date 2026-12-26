"""Scene audio: lines, voices, takes and the timeline that arranges them."""

import asyncio
import hashlib
from collections import Counter
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4, uuid5

from sqlalchemy import cast, delete, func, select
from sqlalchemy.dialects.postgresql import JSONB, JSONPATH, distinct_on

from app.ai.speech import SpeechProvider
from app.authz.catalog import PermissionKey as P
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import UniverseAsset, UniverseEntity
from app.models.enums import AssetKind
from app.models.sound import (
    AudioAssetLink,
    AudioProject,
    AudioTimeline,
    CharacterVoiceProfile,
    DialogueLine,
    VoiceRecording,
)
from app.motion import schemas as motion_schemas
from app.motion import service as motion
from app.sound import schemas as s
from app.sound.extract import Cast, extract
from app.storage.base import AssetStorage
from app.stories.intelligence import reading_order
from app.stories.schemas import Section
from app.stories.service import Desk

MAX_LINES = 400


def invalid(reason: str) -> AppError:
    return AppError("invalid_audio", reason, 422)


async def project(
    d: Desk,
    pid: UUID,
    expected: int | None = None,
    *,
    archived: bool = False,
    lock: bool = False,
) -> AudioProject:
    q = select(AudioProject).where(
        AudioProject.id == pid, AudioProject.universe_id == d.universe.id
    )
    p = await d.db.scalar(q.with_for_update(key_share=True) if lock else q)
    if not p or (p.archived_at and not archived):
        raise NotFoundError()
    if expected is not None and p.version != expected:
        raise ConflictError(
            "stale_version",
            "Someone saved a newer timeline. Download your draft before reloading.",
        )
    return p


async def read(d: Desk, p: AudioProject, version: int | None = None) -> s.Mix:
    mix = await d.db.scalar(
        select(AudioTimeline.mix).where(
            AudioTimeline.project_id == p.id,
            AudioTimeline.version == (p.version if version is None else version),
        )
    )
    if mix is None:
        raise NotFoundError()
    return s.Mix.model_validate(mix)


async def save(d: Desk, p: AudioProject, mix: s.Mix, note: str) -> s.SoundCard:
    d.require(P.CONTENT_EDIT)
    clips = [c for t in mix.tracks for c in t.clips]
    await motion.cast(d, {c.character_id for c in clips if c.character_id})
    found = await motion.media(d, {c.asset_id for c in clips if c.asset_id})
    if any(not a.content_type.startswith("audio/") for a in found.values()):
        raise invalid("Only audio files can go on this timeline")
    await d.db.execute(delete(AudioAssetLink).where(AudioAssetLink.project_id == p.id))
    d.db.add_all(
        AudioAssetLink(project_id=p.id, author_id=d.actor, asset_id=key)
        for key in found
    )
    p.version += 1
    d.db.add(
        AudioTimeline(
            project_id=p.id,
            version=p.version,
            author_id=d.actor,
            note=note,
            mix=mix.model_dump(mode="json"),
        )
    )
    await d.db.commit()
    await d.db.refresh(p)
    return s.SoundCard.model_validate(p, from_attributes=True)


async def script(d: Desk, p: AudioProject) -> list[Section]:
    if not p.story_id:
        return []
    return reading_order(
        await d.read(p.story_id, await d.version(p.story_id, p.source_id))
    )


async def lines(d: Desk, p: AudioProject, *, lock: bool = False) -> list[DialogueLine]:
    q = (
        select(DialogueLine)
        .where(DialogueLine.project_id == p.id)
        .order_by(DialogueLine.position, DialogueLine.id)
    )
    return list(await d.db.scalars(q.with_for_update() if lock else q))


async def bring(d: Desk, p: AudioProject, section_id: UUID, narration: bool) -> int:
    """Append a scene's lines, or a chapter's scenes, skipping ones already there."""
    d.require(P.CONTENT_EDIT)
    sections = await script(d, p)
    root = next((x for x in sections if x.id == section_id), None)
    if not root or root.kind not in ("chapter", "scene"):
        raise invalid("Choose a chapter or scene from the connected story")
    wanted = {root.id}
    for x in sections:
        if x.parent_id in wanted:
            wanted.add(x.id)
    rows = await d.db.execute(
        select(UniverseEntity.id, UniverseEntity.name).where(
            UniverseEntity.universe_id == d.universe.id,
            UniverseEntity.entity_type == "character",
            UniverseEntity.deleted_at.is_(None),
        )
    )
    everyone = {key: name for key, name in rows.all()}
    held = await lines(d, p, lock=True)
    # Counted, so a line spoken twice in a scene is imported twice.
    known = Counter((x.section_id, x.text, x.narrator) for x in held)
    end = max((x.position for x in held), default=-1) + 1
    fresh: list[DialogueLine] = []
    for x in sections:
        if x.id not in wanted or x.kind not in ("chapter", "scene"):
            continue
        # Prefer the scene's own cast, so shared surnames resolve correctly.
        local = {k: n for k, n in everyone.items() if k in x.characters}
        near, wide = Cast(local), Cast(everyone)
        spoken = [*extract(x.body, near, wide), *extract(x.dialogue, near, wide)]
        missing = []
        for found in spoken:
            same = (x.id, found.text, found.narrator)
            if known[same]:
                known[same] -= 1
            else:
                missing.append(found)
        for found in missing:
            # The speaker of an imported line may have been changed since.
            changed = (x.id, found.text, not found.narrator)
            if known[changed]:
                known[changed] -= 1
                continue
            key = found.character_id or (
                None if found.narrator else wide.match(found.speaker)
            )
            if found.narrator and not narration:
                continue
            fresh.append(
                DialogueLine(
                    project_id=p.id,
                    author_id=d.actor,
                    position=end + len(fresh),
                    section_id=x.id,
                    speaker=(everyone[key] if key else found.speaker)[:160],
                    narrator=found.narrator,
                    character_id=key,
                    text=found.text[:3000],
                    delivery=found.delivery[:200],
                )
            )
    if len(held) + len(fresh) > MAX_LINES:
        raise invalid(f"A sound project holds up to {MAX_LINES} lines")
    d.db.add_all(fresh)
    await d.db.commit()
    return len(fresh)


async def create(d: Desk, r: s.SoundStart) -> s.SoundCard:
    d.require(P.CONTENT_CREATE)
    source = None
    if r.story_id:
        await d.story(r.story_id)
        source = (await d.head(r.story_id, None))[1].id
    elif r.section_id:
        raise invalid("Choose a story before a scene")
    p = AudioProject(
        organization_id=d.universe.organization_id,
        universe_id=d.universe.id,
        author_id=d.actor,
        title=r.title,
        version=1,
        story_id=r.story_id,
        source_id=source,
        section_id=r.section_id,
    )
    d.db.add(p)
    await d.db.flush()
    d.db.add(
        AudioTimeline(
            project_id=p.id,
            version=1,
            author_id=d.actor,
            note="Opened sound project",
            mix=s.Mix().model_dump(mode="json"),
        )
    )
    await d.db.flush()
    if r.section_id:
        await bring(d, p, r.section_id, r.narration)
    await d.db.commit()
    await d.db.refresh(p)
    return s.SoundCard.model_validate(p, from_attributes=True)


async def line(d: Desk, p: AudioProject, key: UUID) -> DialogueLine:
    row = await d.db.scalar(
        select(DialogueLine)
        .where(DialogueLine.id == key, DialogueLine.project_id == p.id)
        .with_for_update()
    )
    if not row:
        raise NotFoundError()
    return row


async def write(
    d: Desk, p: AudioProject, r: s.LineInput, key: UUID | None = None
) -> UUID:
    d.require(P.CONTENT_EDIT)
    if r.character_id:
        await motion.cast(d, {r.character_id})
    if key:
        row = await line(d, p, key)
        if isinstance(r, s.LineEdit) and r.revision != row.revision:
            raise ConflictError(
                "stale_line", "Someone else changed this line. Reload to see it."
            )
        row.revision += 1
    else:
        held = await lines(d, p)
        if len(held) >= MAX_LINES:
            raise invalid(f"A sound project holds up to {MAX_LINES} lines")
        row = DialogueLine(
            project_id=p.id,
            author_id=d.actor,
            position=held[-1].position + 1 if held else 0,
            revision=1,
        )
        d.db.add(row)
    for field in ("speaker", "narrator", "character_id", "text", "delivery"):
        setattr(row, field, getattr(r, field))
    await d.db.commit()
    return row.id


async def reorder(d: Desk, p: AudioProject, ids: list[UUID]) -> None:
    d.require(P.CONTENT_EDIT)
    rows = {x.id: x for x in await lines(d, p, lock=True)}
    if len(ids) != len(set(ids)) or set(ids) != rows.keys():
        raise ConflictError("stale_order", "The lines changed. Reload and try again.")
    for i, key in enumerate(ids):
        rows[key].position = i
    await d.db.commit()


def take(r: VoiceRecording) -> str:
    return f"sound/{r.universe_id}/{r.id}.wav"


async def remove(d: Desk, p: AudioProject, key: UUID, storage: AssetStorage) -> None:
    d.require(P.CONTENT_EDIT)
    row = await line(d, p, key)
    # Approved takes are library assets and outlive the line.
    loose = list(
        await d.db.scalars(
            select(VoiceRecording).where(
                VoiceRecording.line_id == key, VoiceRecording.status == "pending"
            )
        )
    )
    await d.db.delete(row)
    await d.db.commit()
    for r in loose:
        try:
            await asyncio.to_thread(storage.delete, take(r))
        except Exception:
            continue


async def profiles(d: Desk) -> list[CharacterVoiceProfile]:
    return list(
        await d.db.scalars(
            select(CharacterVoiceProfile)
            .where(CharacterVoiceProfile.universe_id == d.universe.id)
            .order_by(CharacterVoiceProfile.created_at)
        )
    )


async def save_profile(
    d: Desk, r: s.VoiceProfileInput, provider: str
) -> s.VoiceProfileRead:
    d.require(P.CONTENT_EDIT)
    if r.character_id:
        await motion.cast(d, {r.character_id})
    # Serialises first saves for the same speaker.
    await d.db.execute(
        select(
            func.pg_advisory_xact_lock(
                func.hashtextextended(f"voice:{d.universe.id}:{r.character_id}", 0)
            )
        )
    )
    row = next((x for x in await profiles(d) if x.character_id == r.character_id), None)
    if not row:
        row = CharacterVoiceProfile(
            organization_id=d.universe.organization_id,
            universe_id=d.universe.id,
            author_id=d.actor,
            character_id=r.character_id,
        )
        d.db.add(row)
    row.provider = provider
    for field in ("voice", "voice_name", "language", "delivery", "pace", "pitch"):
        setattr(row, field, getattr(r, field))
    await d.db.commit()
    return s.VoiceProfileRead.model_validate(row, from_attributes=True)


def direction(profile: CharacterVoiceProfile, delivery: str = "") -> str:
    """Short on purpose: long style notes make the voice drift between lines."""
    parts = [
        delivery.strip() or profile.delivery.strip(),
        {"slow": "speaking slowly", "fast": "speaking quickly"}.get(profile.pace, ""),
        {"low": "low pitch", "high": "high pitch"}.get(profile.pitch, ""),
    ]
    return ", ".join(x for x in parts if x)


def request(
    d: Desk,
    profile: CharacterVoiceProfile,
    provider: SpeechProvider,
    text: str,
    delivery: str = "",
    row: DialogueLine | None = None,
) -> VoiceRecording:
    if profile.provider != provider.name:
        raise invalid("Choose a new voice: this one belongs to another provider")
    return VoiceRecording(
        organization_id=d.universe.organization_id,
        universe_id=d.universe.id,
        author_id=d.actor,
        line_id=row.id if row else None,
        character_id=profile.character_id,
        status="queued",
        provider=provider.name,
        model=provider.model,
        voice=profile.voice,
        text=text,
        style=direction(profile, delivery),
    )


async def speak(
    d: Desk, p: AudioProject, ids: list[UUID], provider: SpeechProvider
) -> list[VoiceRecording]:
    d.require(P.CONTENT_EDIT)
    rows = {x.id: x for x in await lines(d, p, lock=True)}
    if not set(ids) <= rows.keys():
        raise NotFoundError()
    busy = set(
        await d.db.scalars(
            select(VoiceRecording.line_id).where(
                VoiceRecording.line_id.in_(ids),
                VoiceRecording.status.in_(["queued", "running"]),
            )
        )
    )
    voices = {x.character_id: x for x in await profiles(d)}
    now = datetime.now(UTC)
    jobs: list[VoiceRecording] = []
    for key in dict.fromkeys(ids):
        row = rows[key]
        if key in busy:
            continue
        if not row.narrator and not row.character_id:
            raise invalid(f"Choose who says “{row.text[:60]}”")
        profile = voices.get(row.character_id)
        if not profile:
            raise invalid(f"Choose a voice for {row.speaker or 'the narrator'} first")
        job = request(d, profile, provider, row.text, row.delivery, row)
        # Rows from one request share a timestamp; keep them in script order.
        job.created_at = now + timedelta(microseconds=len(jobs))
        jobs.append(job)
    d.db.add_all(jobs)
    await d.db.commit()
    return jobs


async def recording(d: Desk, key: UUID, *, lock: bool = False) -> VoiceRecording:
    q = select(VoiceRecording).where(
        VoiceRecording.id == key, VoiceRecording.universe_id == d.universe.id
    )
    row = await d.db.scalar(q.with_for_update() if lock else q)
    if not row:
        raise NotFoundError()
    return row


async def decide(
    d: Desk, p: AudioProject, key: UUID, approve: bool, storage: AssetStorage
) -> None:
    """Approve a take for its line, or go back to one approved earlier."""
    d.require(P.CONTENT_APPROVE)
    r = await recording(d, key, lock=True)
    if not r.line_id:
        raise NotFoundError()
    row = await line(d, p, r.line_id)
    if r.status != "pending" and not (approve and r.status == "approved"):
        raise ConflictError(message="This take is not awaiting review")
    if approve and not r.asset_id:
        if r.status == "approved":
            raise ConflictError(message="This recording was deleted from the library")
        data = await asyncio.to_thread(storage.get, take(r))
        asset = UniverseAsset(
            id=uuid4(),
            universe_id=d.universe.id,
            organization_id=d.universe.organization_id,
            entity_id=r.character_id,
            kind=AssetKind.VOICE_RECORDING,
            title=f"{row.speaker or 'Narrator'} · {r.text}"[:160],
            description=f"Approved {r.model} recording · {p.title}",
            original_filename=f"voice-{r.id}.wav",
            content_type="audio/wav",
            size_bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            storage_key=take(r),
            uploaded_by_user_id=d.actor,
        )
        d.db.add(asset)
        await d.db.flush()
        r.asset_id = asset.id
    r.status = "approved" if approve else "rejected"
    r.decided_by = d.actor
    if approve:
        row.recording_id = r.id
    await d.db.commit()
    if not approve:
        try:
            await asyncio.to_thread(storage.delete, take(r))
        except Exception:
            return


async def studio(d: Desk, p: AudioProject, speech: s.SpeechState) -> s.SoundStudio:
    rows = await lines(d, p)
    takes: dict[UUID | None, list[s.RecordingRead]] = {}
    latest = (
        select(VoiceRecording)
        .where(
            VoiceRecording.universe_id == d.universe.id,
            VoiceRecording.line_id.in_([x.id for x in rows]),
        )
        .order_by(VoiceRecording.created_at.desc())
    )
    for r in await d.db.scalars(latest):
        takes.setdefault(r.line_id, []).append(
            s.RecordingRead.model_validate(r, from_attributes=True)
        )
    previews = await d.db.scalars(
        select(VoiceRecording)
        .ext(distinct_on(VoiceRecording.character_id))
        .where(
            VoiceRecording.universe_id == d.universe.id,
            VoiceRecording.line_id.is_(None),
        )
        .order_by(VoiceRecording.character_id, VoiceRecording.created_at.desc())
    )
    cuts = await d.db.execute(
        select(AudioTimeline.version, AudioTimeline.note, AudioTimeline.created_at)
        .where(AudioTimeline.project_id == p.id)
        .order_by(AudioTimeline.version.desc())
        .limit(100)
    )
    return s.SoundStudio(
        project=s.SoundCard.model_validate(p, from_attributes=True),
        mix=await read(d, p),
        lines=[
            s.LineRead(
                id=x.id,
                revision=x.revision,
                section_id=x.section_id,
                recording_id=x.recording_id,
                speaker=x.speaker,
                narrator=x.narrator,
                character_id=x.character_id,
                text=x.text,
                delivery=x.delivery,
                recordings=takes.get(x.id, []),
            )
            for x in rows
        ],
        cuts=[s.SoundCut.model_validate(c, from_attributes=True) for c in cuts],
        profiles=[
            s.VoiceProfileRead.model_validate(x, from_attributes=True)
            for x in await profiles(d)
        ],
        previews=[
            s.RecordingRead.model_validate(x, from_attributes=True) for x in previews
        ],
        speech=speech,
    )


def reel_of(p: AudioProject, mix: s.Mix) -> motion_schemas.Reel:
    """The timeline in the renderer's own terms."""
    return motion_schemas.Reel(
        title=p.title,
        technique="Audio",
        tracks=[
            motion_schemas.Track(
                title=t.title,
                kind=t.kind,
                hidden=t.hidden,
                clips=[
                    motion_schemas.Clip(**c.model_dump(exclude={"line_id"}))
                    for c in t.clips
                ],
            )
            for t in mix.tracks
        ],
    )


async def attach(d: Desk, p: AudioProject, r: s.Attach) -> s.Attached:
    """Copy the saved mix into an animation, replacing what was sent before."""
    d.require(P.CONTENT_EDIT)
    mix = await read(d, p)
    a = await motion.project(d, r.animation_id, r.animation_version, lock=True)
    reel = await motion.read(d, a)
    at = 0
    for shot in reel.shots:
        if shot.id == r.shot_id:
            break
        at += shot.duration
    else:
        if r.shot_id:
            raise invalid("Choose a shot from this animation")
        at = 0
    # Sending to another animation leaves the earlier one as it was.
    # Every track this project ever saved, so one removed since is replaced too.
    saved: Iterable[str] = await d.db.scalars(
        select(
            func.jsonb_path_query(
                AudioTimeline.mix, cast("$.tracks[*].id", JSONPATH), type_=JSONB
            )
        )
        .where(AudioTimeline.project_id == p.id)
        .distinct()
    )
    own = {str(uuid5(p.id, str(key))) for key in saved}
    keep = [t for t in reel.tracks if str(t.id) not in own]
    sent = []
    for t in mix.tracks:
        if t.hidden or not t.clips:
            continue
        clips = []
        for c in t.clips:
            start = c.start + at
            if start + c.length > 600000:
                raise invalid("This audio runs past the ten-minute animation limit")
            data = c.model_dump(exclude={"line_id", "id"}) | {
                "start": start,
                "shot_id": r.shot_id,
            }
            if not r.captions:
                data["text"] = ""
            clips.append(motion_schemas.Clip(**data))
        sent.append(
            motion_schemas.Track(
                id=uuid5(p.id, str(t.id)),
                title=f"{p.title} · {t.title}"[:120],
                kind=t.kind,
                clips=clips,
            )
        )
    if not sent:
        raise invalid("Add audio to the timeline and save it first")
    reel = motion_schemas.Reel.model_validate(
        reel.model_dump() | {"tracks": [t.model_dump() for t in [*keep, *sent]]}
    )
    p.animation_id = a.id
    card = await motion.snapshot(d, a, reel, f"Audio from {p.title}"[:120])
    return s.Attached(
        animation_id=a.id,
        animation_version=card.version,
        clips=sum(len(t.clips) for t in sent),
    )


async def settle(d: Desk, p: AudioProject, action: str) -> None:
    d.require(P.CONTENT_APPROVE)
    p.archived_at = datetime.now(UTC) if action == "archive" else None
    await d.db.commit()
