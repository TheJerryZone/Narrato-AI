"""Provider-neutral image generation with optional reference-image conditioning."""

import base64
import binascii
from dataclasses import dataclass
from typing import Protocol

import httpx
from fastapi import Request

from app.ai.types import AIProviderError
from app.core.config import Settings
from app.core.errors import ServiceUnavailableError


@dataclass(frozen=True, slots=True)
class ReferenceImage:
    data: bytes
    content_type: str


@dataclass(frozen=True, slots=True)
class GeneratedImage:
    data: bytes
    content_type: str


class ImageProvider(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def model(self) -> str: ...

    async def generate(
        self, prompt: str, references: list[ReferenceImage]
    ) -> GeneratedImage: ...


class GeminiImageProvider:
    conditioning = True
    editing = True

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_s: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout_s = timeout_s
        self._transport = transport

    @property
    def name(self) -> str:
        return "gemini"

    @property
    def model(self) -> str:
        return self._model

    async def generate(
        self, prompt: str, references: list[ReferenceImage]
    ) -> GeneratedImage:
        parts: list[dict[str, object]] = [
            {
                "inlineData": {
                    "mimeType": image.content_type,
                    "data": base64.b64encode(image.data).decode(),
                }
            }
            for image in references
        ]
        parts.append({"text": prompt})
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout_s, transport=self._transport
            ) as client:
                response = await client.post(
                    "https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{self._model}:generateContent",
                    headers={"x-goog-api-key": self._api_key},
                    json={
                        "contents": [{"role": "user", "parts": parts}],
                        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
                    },
                )
        except httpx.HTTPError as exc:
            raise AIProviderError(
                "ai_provider_unavailable", "The image provider could not be reached"
            ) from exc
        if response.status_code == 429:
            raise AIProviderError(
                "ai_quota_exceeded",
                "The image provider refused: this API key has no image quota left",
            )
        if response.status_code != 200:
            raise AIProviderError(
                "ai_provider_unavailable",
                f"The image provider returned an error ({response.status_code})",
            )
        try:
            for candidate in response.json().get("candidates") or []:
                for part in (candidate.get("content") or {}).get("parts") or []:
                    inline = part.get("inlineData")
                    if inline:
                        return GeneratedImage(
                            data=base64.b64decode(inline["data"], validate=True),
                            content_type=inline["mimeType"],
                        )
        except (ValueError, KeyError, AttributeError, binascii.Error) as exc:
            raise AIProviderError(
                "ai_output_invalid", "The image provider returned unreadable data"
            ) from exc
        raise AIProviderError(
            "ai_output_blocked", "The image provider returned no image"
        )


def build_image_provider(settings: Settings) -> ImageProvider | None:
    key = settings.gemini_api_key
    if settings.ai_default_provider != "gemini" or key is None:
        return None
    return GeminiImageProvider(
        api_key=key.get_secret_value().strip(),
        model=settings.gemini_image_model,
        timeout_s=settings.ai_request_timeout_s,
    )


def get_image_provider(request: Request) -> ImageProvider:
    provider: ImageProvider | None = request.app.state.image_provider
    if provider is None:
        raise ServiceUnavailableError(
            "ai_unavailable", "Image generation is not configured on this server"
        )
    return provider
