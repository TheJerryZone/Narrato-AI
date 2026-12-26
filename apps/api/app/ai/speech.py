"""Provider-neutral text to speech. Each request voices one line with one speaker."""

import base64
import binascii
import io
import wave
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.ai.types import AIProviderError
from app.core.config import Settings

ROOT = "https://generativelanguage.googleapis.com/v1beta"
SHORT_WAIT = 180


class SpeechBusyError(AIProviderError):
    """The provider asked for a pause; the same request can be sent again."""

    def __init__(self, message: str, wait: float) -> None:
        super().__init__("ai_provider_unavailable", message)
        self.wait = wait


@dataclass(frozen=True, slots=True)
class Voice:
    id: str
    name: str
    language: str
    accent: str
    gender: str
    pitch: str
    description: str


@dataclass(frozen=True, slots=True)
class Speech:
    data: bytes
    duration_ms: int
    usage: str | None = None


class SpeechProvider(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def model(self) -> str: ...

    async def voices(self, language: str, gender: str, search: str) -> list[Voice]: ...

    async def speak(self, text: str, voice: str, style: str) -> Speech: ...


def measure(data: bytes) -> int:
    """Length of a WAV file, or an error when it holds no sound."""
    try:
        with wave.open(io.BytesIO(data)) as sound:
            size = sound.getnchannels() * sound.getsampwidth()
            frames = len(sound.readframes(sound.getnframes())) // size
            length = round(frames * 1000 / sound.getframerate())
    except (wave.Error, EOFError, ZeroDivisionError) as exc:
        raise AIProviderError(
            "ai_output_invalid", "The voice provider returned unreadable audio"
        ) from exc
    if length < 40:
        raise AIProviderError(
            "ai_output_invalid", "The voice provider returned an empty recording"
        )
    return length


def refusal(response: httpx.Response) -> AIProviderError:
    if response.status_code == 429:
        header = response.headers.get("retry-after", "")
        wait = int(header) if header.isdigit() else None
        if wait is not None and wait <= SHORT_WAIT:
            return SpeechBusyError("The voice provider's rate limit was reached", wait)
        return AIProviderError(
            "ai_quota_exceeded",
            "The voice provider refused: this API key has used its voice quota",
        )
    if response.status_code >= 500:
        return SpeechBusyError("The voice provider is busy", 20)
    return AIProviderError(
        "ai_provider_unavailable",
        f"The voice provider refused this request ({response.status_code})",
    )


class GeminiSpeechProvider:
    """Gemini TTS through the Interactions API (ai.google.dev, speech-generation)."""

    name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_s: float = 120,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.model = model
        self._headers = {"x-goog-api-key": api_key}
        self._timeout_s = timeout_s
        self._transport = transport

    async def _call(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout_s, transport=self._transport
            ) as client:
                response = await client.request(
                    method, f"{ROOT}/{path}", headers=self._headers, **kwargs
                )
        except httpx.HTTPError as exc:
            raise SpeechBusyError(
                "The voice provider could not be reached", 20
            ) from exc
        if response.status_code != 200:
            raise refusal(response)
        try:
            return dict(response.json())
        except (ValueError, TypeError) as exc:
            raise AIProviderError(
                "ai_output_invalid", "The voice provider returned unreadable data"
            ) from exc

    async def voices(self, language: str, gender: str, search: str) -> list[Voice]:
        # Only catalogue voices: cloned voices need consent handling first.
        params = {"type": "prebuilt", "page_size": "100"}
        params |= {
            k: v
            for k, v in (
                ("language_code", language),
                ("gender", gender),
                ("search", search),
            )
            if v
        }
        payload = await self._call("GET", "voices", params=params)
        return [
            Voice(
                id=str(v["id"]),
                name=str(v.get("display_name") or v["id"]),
                language=str(v.get("language_code") or ""),
                accent=str(v.get("accent") or ""),
                gender=str(v.get("gender") or ""),
                pitch=str(v.get("pitch") or ""),
                description=str(v.get("description") or ""),
            )
            for v in payload.get("voices") or []
            if v.get("id")
        ]

    async def speak(self, text: str, voice: str, style: str) -> Speech:
        content: dict[str, Any] = {"type": "text", "text": text}
        if style:
            content["annotations"] = [{"type": "speech_metadata", "style": style}]
        payload = await self._call(
            "POST",
            "interactions",
            json={
                "model": self.model,
                "input": [{"type": "user_input", "content": [content]}],
                "response_format": {"type": "audio", "mime_type": "audio/wav"},
                "generation_config": {"speech_config": [{"voice": voice}]},
            },
        )
        try:
            clips = [
                part["data"]
                for step in payload.get("steps") or []
                if step.get("type") == "model_output"
                for part in step.get("content") or []
                if part.get("type") == "audio"
            ]
            data = base64.b64decode(clips[-1], validate=True) if clips else b""
            tokens = (payload.get("usage") or {}).get("total_tokens")
        except (KeyError, AttributeError, TypeError, binascii.Error) as exc:
            raise AIProviderError(
                "ai_output_invalid", "The voice provider returned unreadable data"
            ) from exc
        if not data:
            raise AIProviderError(
                "ai_output_blocked", "The voice provider returned no audio"
            )
        return Speech(data, measure(data), f"{tokens} tokens" if tokens else None)


def build_speech_provider(settings: Settings) -> SpeechProvider | None:
    key = settings.gemini_api_key
    if settings.ai_default_provider != "gemini" or key is None:
        return None
    return GeminiSpeechProvider(
        api_key=key.get_secret_value().strip(), model=settings.gemini_speech_model
    )
