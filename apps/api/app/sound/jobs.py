"""Recording queue. Rate-limited requests wait and run again on their own."""

import asyncio
import logging
import time
from datetime import UTC, datetime, timedelta

from fastapi import FastAPI
from sqlalchemy import or_, select, update

from app.ai.speech import SpeechBusyError, SpeechProvider
from app.ai.types import AIProviderError
from app.auth.principal import Principal
from app.authz.catalog import PermissionKey as P
from app.authz.service import resolve_universe_access
from app.core.errors import AppError
from app.models.sound import VoiceRecording
from app.sound.service import take

log = logging.getLogger(__name__)
ATTEMPTS = 6


async def speak_one(app: FastAPI) -> bool:
    async with app.state.session_factory() as db:
        now = datetime.now(UTC)
        await db.execute(
            update(VoiceRecording)
            .where(
                VoiceRecording.status == "running",
                VoiceRecording.updated_at < now - timedelta(minutes=10),
            )
            .values(status="failed", error="The worker was interrupted. Try again.")
        )
        job = await db.scalar(
            select(VoiceRecording)
            .where(
                VoiceRecording.status == "queued",
                or_(
                    VoiceRecording.run_after.is_(None), VoiceRecording.run_after <= now
                ),
            )
            .order_by(VoiceRecording.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if job is None:
            await db.commit()
            return False
        job.status = "running"
        job.attempts += 1
        job.run_after = None
        await db.commit()
        began = time.monotonic()
        try:
            if not job.author_id:
                raise AppError("author_missing", "The person who asked has left", 409)
            await resolve_universe_access(
                db, Principal(job.author_id, ""), job.universe_id, P.CONTENT_EDIT
            )
            provider: SpeechProvider | None = app.state.speech_provider
            if not provider or provider.name != job.provider:
                raise AppError(
                    "speech_unavailable", "The voice provider changed. Try again.", 409
                )
            await db.commit()
            job.model = provider.model
            speech = await asyncio.wait_for(
                provider.speak(job.text, job.voice, job.style), timeout=180
            )
            await asyncio.to_thread(
                app.state.storage.put, take(job), speech.data, "audio/wav"
            )
            job.status = "pending" if job.line_id else "ready"
            job.error = None
            job.usage = speech.usage
            job.duration_ms = speech.duration_ms
            app.state.speech_last_error = None
        except SpeechBusyError as exc:
            if job.attempts < ATTEMPTS:
                job.status = "queued"
                job.run_after = datetime.now(UTC) + timedelta(seconds=exc.wait + 1)
                job.error = f"{exc}. Trying again shortly."
                # The limit covers the whole key, so hold the other lines too.
                await db.execute(
                    update(VoiceRecording)
                    .where(
                        VoiceRecording.status == "queued",
                        VoiceRecording.id != job.id,
                        VoiceRecording.provider == job.provider,
                        or_(
                            VoiceRecording.run_after.is_(None),
                            VoiceRecording.run_after < job.run_after,
                        ),
                    )
                    .values(run_after=job.run_after)
                )
            else:
                job.status, job.error = "failed", f"{exc}. Try again later."
                app.state.speech_last_error = str(exc)
        except AIProviderError as exc:
            job.status, job.error = "failed", str(exc)[:500]
            app.state.speech_last_error = job.error
        except AppError as exc:
            job.status, job.error = "failed", exc.message
        except Exception:
            log.exception("Recording %s failed", job.id)
            job.status, job.error = "failed", "This recording failed. Try again."
        job.processing_ms = round((time.monotonic() - began) * 1000)
        await db.commit()
        return True


async def worker(app: FastAPI) -> None:
    signal: asyncio.Event = app.state.speech_signal
    while True:
        try:
            if not await speak_one(app):
                try:
                    await asyncio.wait_for(signal.wait(), timeout=5)
                except TimeoutError:
                    pass
                signal.clear()
        except Exception:
            log.warning("Recording queue unavailable; retrying")
            await asyncio.sleep(10)
