import asyncio
import hashlib
import subprocess
import tempfile
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select

from app.ai.speech import SpeechProvider
from app.ai.types import AIProviderError
from app.api.v1.stories import scope
from app.auth.rate_limit import rate_limit_key
from app.authz.catalog import PermissionKey as P
from app.core.errors import (
    AppError,
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.models import UniverseAsset
from app.models.enums import AssetKind
from app.models.sound import AudioProject
from app.motion.compose import asset_ids, duration
from app.motion.render import RenderError, export_audio
from app.motion.service import media
from app.schemas.common import API_ERROR_RESPONSES
from app.sound import schemas as s
from app.sound import service as svc
from app.sound.effects import EFFECTS, effect
from app.stories.service import Desk
from app.universe.asset_service import upload_asset

router = APIRouter(
    prefix="/universes/{universe_id}/sound",
    tags=["sound"],
    responses=API_ERROR_RESPONSES,
)
EXPORT_BYTES = 300 * 1024 * 1024
PRIVATE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def access(desk: Desk = Depends(scope)) -> Desk:
    desk.require(P.ASSETS_READ)
    return desk


def speech(request: Request) -> SpeechProvider:
    provider: SpeechProvider | None = request.app.state.speech_provider
    if not provider:
        raise ServiceUnavailableError(
            "speech_unavailable",
            "Voice generation is not set up. Add GEMINI_API_KEY and set "
            "AI_DEFAULT_PROVIDER=gemini on the API server.",
        )
    return provider


async def limit(
    request: Request, d: Desk, count: int, name: str = "speech", hourly: int = 300
) -> None:
    limiter = request.app.state.rate_limiter
    for scope_name, key, ceiling, window in (
        (f"{name}_user", d.actor, hourly, 3600),
        (f"{name}_org", d.universe.organization_id, 2000, 86400),
    ):
        for _ in range(count):
            hit = await limiter.hit(
                rate_limit_key(scope_name, str(key)), ceiling, window
            )
            if not hit.allowed:
                raise AppError(
                    "rate_limited",
                    "Limit reached; please wait before retrying",
                    429,
                    headers={"Retry-After": str(hit.retry_after_s)},
                )


@router.get("")
async def list_sound(d: Desk = Depends(access)) -> list[s.SoundCard]:
    rows = await d.db.scalars(
        select(AudioProject)
        .where(AudioProject.universe_id == d.universe.id)
        .order_by(AudioProject.updated_at.desc())
    )
    return [s.SoundCard.model_validate(p, from_attributes=True) for p in rows]


@router.post("", status_code=201)
async def create_sound(payload: s.SoundStart, d: Desk = Depends(access)) -> s.SoundCard:
    return await svc.create(d, payload)


@router.get("/voices")
async def list_voices(
    language: str = "",
    gender: Literal["", "female", "male", "neutral"] = "",
    search: str = "",
    d: Desk = Depends(access),
    provider: SpeechProvider = Depends(speech),
) -> list[s.VoiceRead]:
    try:
        found = await provider.voices(language[:20], gender, search[:80])
    except AIProviderError as exc:
        raise ServiceUnavailableError("speech_failed", str(exc)) from exc
    return [s.VoiceRead.model_validate(v, from_attributes=True) for v in found]


@router.put("/profiles")
async def save_voice(
    payload: s.VoiceProfileInput,
    d: Desk = Depends(access),
    provider: SpeechProvider = Depends(speech),
) -> s.VoiceProfileRead:
    return await svc.save_profile(d, payload, provider.name)


@router.post("/profiles/preview", status_code=202)
async def preview_voice(
    payload: s.PreviewInput,
    request: Request,
    d: Desk = Depends(access),
    provider: SpeechProvider = Depends(speech),
) -> s.RecordingRead:
    d.require(P.CONTENT_EDIT)
    profile = next(
        (x for x in await svc.profiles(d) if x.character_id == payload.character_id),
        None,
    )
    if not profile:
        raise svc.invalid("Save a voice before previewing it")
    job = svc.request(d, profile, provider, payload.text)
    await limit(request, d, 1)
    d.db.add(job)
    await d.db.commit()
    request.app.state.speech_signal.set()
    return s.RecordingRead.model_validate(job, from_attributes=True)


@router.get("/recordings/{key}/audio")
async def play_recording(
    key: UUID, request: Request, d: Desk = Depends(access)
) -> Response:
    r = await svc.recording(d, key)
    if r.status not in ("pending", "ready", "approved"):
        raise NotFoundError()
    try:
        data = await asyncio.to_thread(request.app.state.storage.get, svc.take(r))
    except Exception as exc:
        raise NotFoundError() from exc
    return Response(data, media_type="audio/wav", headers=PRIVATE)


@router.get("/effects")
async def list_effects(d: Desk = Depends(access)) -> list[s.EffectRead]:
    rows = await d.db.execute(
        select(UniverseAsset.original_filename, UniverseAsset.id).where(
            UniverseAsset.universe_id == d.universe.id,
            UniverseAsset.deleted_at.is_(None),
            UniverseAsset.original_filename.in_([f"narrato-{k}.wav" for k in EFFECTS]),
        )
    )
    held = {name: key for name, key in rows.all()}
    return [
        s.EffectRead(key=k, title=v[0], asset_id=held.get(f"narrato-{k}.wav"))
        for k, v in EFFECTS.items()
    ]


@router.get("/effects/{key}/audio")
async def play_effect(key: str, d: Desk = Depends(access)) -> Response:
    data = await asyncio.to_thread(effect, key)
    return Response(data, media_type="audio/wav", headers=PRIVATE)


@router.post("/effects/{key}")
async def keep_effect(
    key: str, request: Request, d: Desk = Depends(access)
) -> s.EffectRead:
    """Add a built-in effect to the universe library once, then reuse it."""
    d.require(P.ASSETS_UPLOAD)
    data = await asyncio.to_thread(effect, key)
    held = await d.db.scalar(
        select(UniverseAsset.id)
        .where(
            UniverseAsset.universe_id == d.universe.id,
            UniverseAsset.sha256 == hashlib.sha256(data).hexdigest(),
            UniverseAsset.deleted_at.is_(None),
        )
        .limit(1)
    )
    title = EFFECTS[key][0]
    if not held:
        asset = await upload_asset(
            d.db,
            storage=request.app.state.storage,
            universe=d.universe,
            data=data,
            filename=f"narrato-{key}.wav",
            content_type="audio/wav",
            kind=AssetKind.SOUND_EFFECT,
            title=title,
            description="Built-in effect synthesised by Narrato",
            entity_id=None,
            actor_user_id=d.actor,
        )
        held = asset.id
    return s.EffectRead(key=key, title=title, asset_id=held)


@router.get("/{pid}")
async def read_sound(
    pid: UUID, request: Request, d: Desk = Depends(access)
) -> s.SoundStudio:
    provider: SpeechProvider | None = request.app.state.speech_provider
    return await svc.studio(
        d,
        await svc.project(d, pid),
        s.SpeechState(
            configured=provider is not None,
            provider=provider.name if provider else None,
            model=provider.model if provider else None,
            last_error=request.app.state.speech_last_error,
        ),
    )


@router.get("/{pid}/cuts/{version}")
async def read_sound_cut(pid: UUID, version: int, d: Desk = Depends(access)) -> s.Mix:
    return await svc.read(d, await svc.project(d, pid), version)


@router.post("/{pid}/cuts")
async def save_sound(
    pid: UUID, payload: s.MixSave, d: Desk = Depends(access)
) -> s.SoundCard:
    p = await svc.project(d, pid, payload.version, lock=True)
    return await svc.save(d, p, payload.mix, payload.note)


@router.post("/{pid}/import")
async def import_lines(
    pid: UUID, payload: s.LineImport, d: Desk = Depends(access)
) -> int:
    p = await svc.project(d, pid, lock=True)
    return await svc.bring(d, p, payload.section_id, payload.narration)


@router.post("/{pid}/lines", status_code=201)
async def add_line(pid: UUID, payload: s.LineInput, d: Desk = Depends(access)) -> UUID:
    return await svc.write(d, await svc.project(d, pid, lock=True), payload)


@router.put("/{pid}/lines/{key}")
async def edit_line(
    pid: UUID, key: UUID, payload: s.LineEdit, d: Desk = Depends(access)
) -> UUID:
    return await svc.write(d, await svc.project(d, pid), payload, key)


@router.delete("/{pid}/lines/{key}", status_code=204)
async def delete_line(
    pid: UUID, key: UUID, request: Request, d: Desk = Depends(access)
) -> None:
    await svc.remove(d, await svc.project(d, pid), key, request.app.state.storage)


@router.post("/{pid}/order", status_code=204)
async def order_lines(
    pid: UUID, payload: s.LineOrder, d: Desk = Depends(access)
) -> None:
    await svc.reorder(d, await svc.project(d, pid, lock=True), payload.lines)


@router.post("/{pid}/speak", status_code=202)
async def speak_lines(
    pid: UUID,
    payload: s.SpeakInput,
    request: Request,
    d: Desk = Depends(access),
    provider: SpeechProvider = Depends(speech),
) -> list[s.RecordingRead]:
    p = await svc.project(d, pid, lock=True)
    d.require(P.CONTENT_EDIT)
    await limit(request, d, len(set(payload.lines)))
    jobs = await svc.speak(d, p, payload.lines, provider)
    request.app.state.speech_signal.set()
    return [s.RecordingRead.model_validate(j, from_attributes=True) for j in jobs]


@router.post("/{pid}/recordings/{key}/review", status_code=204)
async def review_recording(
    pid: UUID,
    key: UUID,
    payload: s.RecordingDecision,
    request: Request,
    d: Desk = Depends(access),
) -> None:
    p = await svc.project(d, pid)
    await svc.decide(d, p, key, payload.approve, request.app.state.storage)


@router.post("/{pid}/attach")
async def attach_sound(
    pid: UUID, payload: s.Attach, d: Desk = Depends(access)
) -> s.Attached:
    p = await svc.project(d, pid, payload.version, lock=True)
    return await svc.attach(d, p, payload)


@router.post("/{pid}/review", status_code=204)
async def review_sound(
    pid: UUID, payload: s.SoundDecision, d: Desk = Depends(access)
) -> None:
    p = await svc.project(d, pid, archived=True, lock=True)
    await svc.settle(d, p, payload.action)


@router.get("/{pid}/export")
async def export_sound(
    pid: UUID,
    request: Request,
    kind: Literal["mp3", "wav"] = "mp3",
    d: Desk = Depends(access),
) -> Response:
    p = await svc.project(d, pid)
    reel = svc.reel_of(p, await svc.read(d, p))
    if not duration(reel):
        raise svc.invalid("Add audio to the timeline and save it first")
    files = await media(d, asset_ids(reel))
    if sum(a.size_bytes for a in files.values()) > EXPORT_BYTES:
        raise svc.invalid("This timeline uses more than 300 MiB of files to export")
    await limit(request, d, 1, "sound_export", 60)
    sources = {k: a.storage_key for k, a in files.items()}
    await d.db.commit()
    storage = request.app.state.storage
    busy: asyncio.Semaphore = request.app.state.audio_exports

    def work() -> bytes:
        with tempfile.TemporaryDirectory() as folder:
            files = {}
            for key, name in sources.items():
                files[key] = Path(folder) / str(key)
                files[key].write_bytes(storage.get(name))
            target = Path(folder) / f"scene.{kind}"
            export_audio(reel, files, target)
            return target.read_bytes()

    if busy.locked():
        raise ConflictError("export_busy", "Another export is running. Try again soon.")
    async with busy:
        try:
            data = await asyncio.to_thread(work)
        except (RenderError, OSError, subprocess.SubprocessError) as exc:
            raise svc.invalid(
                "The audio could not be exported. Check the files on the timeline."
            ) from exc
    return Response(
        data,
        media_type="audio/mpeg" if kind == "mp3" else "audio/wav",
        headers={
            **PRIVATE,
            "Content-Disposition": f'attachment; filename="narrato-scene.{kind}"',
        },
    )
