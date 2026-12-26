"""Durable generation and render queues. Results never replace existing clips."""

import asyncio
import hashlib
import logging
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import FastAPI
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.images import ImageProvider, ReferenceImage
from app.ai.types import AIProviderError
from app.ai.video import VideoProvider, VideoRequest
from app.auth.principal import Principal
from app.authz.catalog import PermissionKey as P
from app.authz.service import resolve_universe_access
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import CharacterProfile, UniverseAsset, UniverseEntity
from app.models.animation import AnimationProject, MotionGeneration, RenderJob
from app.models.enums import AssetKind
from app.motion import schemas as s
from app.motion import service as svc
from app.motion.compose import asset_ids, duration
from app.motion.render import RenderError, render
from app.motion.styles import MODES, language
from app.storage.base import AssetStorage
from app.stories.service import Desk
from app.visual import service as visual
from app.visual.frames import inputs, normalize

log = logging.getLogger(__name__)
MIME = {"image": "image/png", "video": "video/mp4", "mp4": "video/mp4"}


async def brief(
    d: Desk, reel: s.Reel, kind: str, shot_id: UUID | None
) -> s.GenerationBrief:
    shot = next((x for x in reel.shots if x.id == shot_id), None)
    if shot_id and not shot:
        raise NotFoundError()
    lines: list[str] = []
    refs: list[UUID] = []
    if shot:
        lines = [
            f"{label}: {text}"
            for label, text in (
                ("Shot", shot.title),
                ("Action", shot.action),
                ("Expression", shot.expression),
                ("Environment", shot.environment),
                ("Framing", shot.framing),
                ("Camera", shot.camera if kind == "video" else ""),
            )
            if text.strip()
        ]
        rows = await d.db.execute(
            select(UniverseEntity.id, UniverseEntity.name, CharacterProfile.appearance)
            .outerjoin(
                CharacterProfile, CharacterProfile.character_id == UniverseEntity.id
            )
            .where(
                UniverseEntity.id.in_(shot.characters),
                UniverseEntity.universe_id == d.universe.id,
                UniverseEntity.deleted_at.is_(None),
            )
        )
        approved = await visual.references(d, set(shot.characters))
        for key, name, appearance in rows:
            look = "; ".join(
                f"{k.replace('_', ' ')} {v}"
                for k, v in (appearance if isinstance(appearance, dict) else {}).items()
                if isinstance(v, str) and v.strip()
            )
            lines.append(f"Character {name}: {look or 'match the references'}")
            own = [r for r in approved if r.character_id == key]
            own.sort(
                key=lambda r: (
                    ("primary", "face", "full_body").index(r.slot.value)
                    if r.slot.value in ("primary", "face", "full_body")
                    else 9
                )
            )
            refs += [r.asset_id for r in own[:3]]
    refs += reel.direction.references
    return s.GenerationBrief(
        style=language(reel, motion=kind == "video"),
        prompt="\n".join(lines)[:8000],
        avoid=MODES[reel.style_mode].avoid,
        references=list(dict.fromkeys(refs))[:6],
    )


async def prepare(
    d: Desk,
    p: AnimationProject,
    r: s.GenerationInput,
    provider: ImageProvider | VideoProvider,
) -> MotionGeneration:
    reel = await svc.read(d, p, r.version)
    if r.shot_id and not any(x.id == r.shot_id for x in reel.shots):
        raise NotFoundError()
    if not r.prompt.strip():
        raise svc.invalid("Write a prompt before generating")
    await visual.assets(d, {i for i in (r.start_id, r.end_id, *r.references) if i})
    style = language(reel, motion=r.kind == "video")
    if r.kind == "video":
        c = provider.capabilities  # type: ignore[union-attr]
        limit = c.end_frame_max_seconds if r.end_id else c.max_seconds
        if not c.min_seconds <= r.seconds <= limit:
            raise svc.invalid(f"Choose {c.min_seconds} to {limit} seconds")
        if r.resolution not in c.resolutions or r.aspect not in c.aspects:
            raise svc.invalid("The video model does not offer that size")
        if r.end_id and not (r.start_id and c.end_frame):
            raise svc.invalid("An end frame needs a start frame and model support")
        if r.start_id and not c.image_to_video:
            raise svc.invalid("The video model cannot start from an image")
        if len(r.references) > c.references:
            raise svc.invalid(f"Use at most {c.references} reference images")
        style += (
            f"\nMotion intensity: {round(r.intensity * 100)} of 100."
            "\nKeep the drawing style, faces, hair, clothing and proportions of the "
            "supplied artwork in every frame. No added text or subtitles."
        )
    else:
        if (r.references or r.start_id) and not getattr(
            provider, "conditioning", False
        ):
            raise svc.invalid("The image model does not accept references")
        style += f"\nAspect {r.aspect}. No lettering, captions or watermark."
    avoid = f"\nAvoid: {r.avoid}" if r.avoid.strip() else ""
    return MotionGeneration(
        project_id=p.id,
        version=r.version,
        author_id=d.actor,
        kind=r.kind,
        shot_id=r.shot_id,
        status="queued",
        provider=provider.name,
        model=provider.model,
        prompt=f"{style}\n{r.prompt}{avoid}",
        settings=r.model_dump(mode="json", exclude={"version", "kind", "shot_id"}),
    )


def stored(job: MotionGeneration) -> str:
    ext = "mp4" if job.kind == "video" else "png"
    return f"motion/{job.project_id}/{job.id}.{ext}"


async def generation(d: Desk, pid: UUID, key: UUID) -> MotionGeneration:
    job = await d.db.scalar(
        select(MotionGeneration)
        .where(MotionGeneration.project_id == pid, MotionGeneration.id == key)
        .with_for_update()
    )
    if not job:
        raise NotFoundError()
    return job


async def decide(
    d: Desk, p: AnimationProject, key: UUID, approve: bool, storage: AssetStorage
) -> None:
    d.require(P.CONTENT_APPROVE)
    job = await generation(d, p.id, key)
    if job.status != "pending":
        raise ConflictError(message="This take is not awaiting review")
    job.decided_by = d.actor
    if approve:
        data = await asyncio.to_thread(storage.get, stored(job))
        asset = UniverseAsset(
            id=uuid4(),
            universe_id=p.universe_id,
            organization_id=p.organization_id,
            kind=AssetKind.REFERENCE_ART if job.kind == "image" else AssetKind.OTHER,
            title=f"Motion {job.kind} · {str(job.id)[:8]}",
            description=f"Approved {job.model} take · {p.title}",
            original_filename=stored(job).rsplit("/", 1)[1],
            content_type=MIME[job.kind],
            size_bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            storage_key=stored(job),
            uploaded_by_user_id=d.actor,
        )
        d.db.add(asset)
        await d.db.flush()
        job.result_id = asset.id
    job.status = "approved" if approve else "rejected"
    await d.db.commit()
    if not approve:
        try:
            await asyncio.to_thread(storage.delete, stored(job))
        except Exception:
            log.warning("Take cleanup failed for %s", job.id)


async def desk(
    db: AsyncSession, job: MotionGeneration | RenderJob
) -> tuple[Desk, AnimationProject]:
    p = await db.get(AnimationProject, job.project_id)
    if not p or not job.author_id:
        raise NotFoundError()
    access = await resolve_universe_access(
        db, Principal(job.author_id, ""), p.universe_id, P.CONTENT_EDIT
    )
    d = Desk(db, access.universe, job.author_id, access.workspace_access.permissions)
    d.require(P.ASSETS_READ)
    return d, p


async def generate_one(app: FastAPI) -> bool:
    async with app.state.session_factory() as db:
        await db.execute(
            update(MotionGeneration)
            .where(
                MotionGeneration.status == "running",
                MotionGeneration.updated_at < datetime.now(UTC) - timedelta(minutes=20),
            )
            .values(
                status="failed", error="Worker interrupted. Review and submit again."
            )
        )
        job = await db.scalar(
            select(MotionGeneration)
            .where(MotionGeneration.status == "queued")
            .order_by(MotionGeneration.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if job is None:
            await db.commit()
            return False
        job.status = "running"
        job.attempts += 1
        await db.commit()
        try:
            d, _ = await desk(db, job)
            r = s.GenerationInput(
                **job.settings, version=job.version, kind=job.kind, shot_id=job.shot_id
            )
            provider = (
                app.state.video_provider
                if job.kind == "video"
                else app.state.image_provider
            )
            if not provider or (provider.name, provider.model) != (
                job.provider,
                job.model,
            ):
                raise svc.invalid("Provider configuration changed")
            order = [i for i in (r.start_id, r.end_id, *r.references) if i]
            images = [
                ReferenceImage(x, "image/jpeg")
                for x in await inputs(d, app.state.storage, order)
            ]
            if job.kind == "video":
                start = images.pop(0) if r.start_id else None
                end = images.pop(0) if r.end_id else None
                video = await asyncio.wait_for(
                    provider.generate(
                        VideoRequest(
                            job.prompt, r.seconds, r.resolution, r.aspect,
                            start, end, tuple(images),
                        )
                    ),
                    timeout=900,
                )  # fmt: skip
                data, job.cost = video.data, video.usage
            else:
                image = await asyncio.wait_for(
                    provider.generate(job.prompt, images), timeout=180
                )
                data = await asyncio.to_thread(normalize, image.data)
            await asyncio.to_thread(
                app.state.storage.put, stored(job), data, MIME[job.kind]
            )
            job.status = "pending"
            job.error = None
            app.state.motion_errors.pop(job.kind, None)
        except AIProviderError as exc:
            retry = exc.code == "ai_provider_unavailable" and job.attempts < 2
            job.status = "queued" if retry else "failed"
            job.error = str(exc)[:500]
            app.state.motion_errors[job.kind] = job.error
        except AppError as exc:
            job.status, job.error = "failed", exc.message
        except Exception:
            log.exception("Motion generation %s failed", job.id)
            job.status = "failed"
            job.error = "Could not process this take. Check the references and retry."
        await db.commit()
        return True


def trimmed(reel: s.Reel, start: int, end: int | None) -> tuple[int, int]:
    total = duration(reel)
    stop = min(total, end) if end else total
    if stop - start < 40:
        raise svc.invalid("Choose a range that contains part of the timeline")
    return start, stop


def output(job: RenderJob) -> str:
    return f"motion/{job.project_id}/renders/{job.id}.{job.settings['kind']}"


async def render_one(app: FastAPI) -> bool:
    async with app.state.session_factory() as db:
        stale = datetime.now(UTC) - timedelta(minutes=5)
        for limit, status in ((RenderJob.attempts < 3, "queued"), (None, "failed")):
            q = update(RenderJob).where(
                RenderJob.status == "running", RenderJob.updated_at < stale
            )
            if limit is not None:
                q = q.where(limit)
            await db.execute(
                q.values(
                    status=status,
                    error="The renderer was interrupted"
                    if status == "failed"
                    else None,
                )
            )
        job = await db.scalar(
            select(RenderJob)
            .where(RenderJob.status == "queued")
            .order_by(RenderJob.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if job is None:
            await db.commit()
            return False
        job.status, job.progress = "running", 0
        job.attempts += 1
        attempt = job.attempts
        await db.commit()
        state = {"progress": 0, "stop": False}

        def report(value: int) -> None:
            state["progress"] = value
            if state["stop"]:
                raise RenderError("Cancelled")

        try:
            d, p = await desk(db, job)
            r = s.RenderInput(**job.settings, version=job.version)
            reel = await svc.read(d, p, job.version)
            sources = await svc.media(d, asset_ids(reel))
            keys = {k: (a.storage_key, a.content_type) for k, a in sources.items()}
            await db.commit()
            with tempfile.TemporaryDirectory() as folder:
                target = Path(folder) / f"out.{r.kind}"

                def work() -> None:
                    files = {}
                    for key, (name, mime) in keys.items():
                        path = Path(folder) / str(key)
                        path.write_bytes(app.state.storage.get(name))
                        files[key] = (path, mime)
                    render(
                        reel,
                        files,
                        target,
                        kind=r.kind,
                        height=r.height,
                        quality=r.quality,
                        progress=report,
                        span=trimmed(reel, r.start, r.end),
                    )

                task = asyncio.create_task(asyncio.to_thread(work))
                try:
                    while not task.done():
                        await asyncio.wait({task}, timeout=1)
                        alive = await db.scalar(
                            update(RenderJob)
                            .where(
                                RenderJob.id == job.id,
                                RenderJob.status == "running",
                                RenderJob.attempts == attempt,
                            )
                            .values(
                                progress=state["progress"], updated_at=datetime.now(UTC)
                            )
                            .returning(RenderJob.id)
                        )
                        await db.commit()
                        state["stop"] = alive is None
                    await task
                finally:
                    state["stop"] = True
                    if not task.done():
                        await asyncio.wait({task}, timeout=10)
                data = await asyncio.to_thread(target.read_bytes)
            await asyncio.to_thread(
                app.state.storage.put,
                output(job),
                data,
                "image/gif" if r.kind == "gif" else "video/mp4",
            )
            values = dict(
                status="done",
                progress=100,
                error=None,
                storage_key=output(job),
                size=len(data),
            )
        except (RenderError, AppError) as exc:
            message = exc.message if isinstance(exc, AppError) else str(exc)
            values = dict(status="failed", error=message)
        except Exception:
            log.exception("Render %s failed", job.id)
            values = dict(
                status="failed",
                error="The render failed. Your timeline and artwork are unchanged.",
            )
        await db.execute(
            update(RenderJob)
            .where(
                RenderJob.id == job.id,
                RenderJob.status == "running",
                RenderJob.attempts == attempt,
            )
            .values(**values)
        )
        await db.commit()
        return True


async def worker(app: FastAPI, kind: str) -> None:
    signal: asyncio.Event = app.state.motion_signals[kind]
    step = render_one if kind == "render" else generate_one
    while True:
        try:
            if not await step(app):
                try:
                    await asyncio.wait_for(signal.wait(), timeout=10)
                except TimeoutError:
                    pass
                signal.clear()
        except Exception:
            log.warning("Motion %s queue unavailable; retrying", kind)
            await asyncio.sleep(10)
