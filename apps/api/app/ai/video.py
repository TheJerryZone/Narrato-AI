"""Provider-neutral video generation. Capabilities describe what may be requested."""

import asyncio
import base64
import binascii
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import urlsplit

import httpx

from app.ai.images import ReferenceImage
from app.ai.types import AIProviderError
from app.core.config import Settings

HOST = "generativelanguage.googleapis.com"
MAX_VIDEO = 60 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class VideoCapabilities:
    text_to_video: bool
    image_to_video: bool
    end_frame: bool
    references: int
    min_seconds: int
    max_seconds: int
    end_frame_max_seconds: int
    resolutions: tuple[str, ...]
    aspects: tuple[str, ...]
    negative_prompt: bool
    video_editing: bool
    formats: tuple[str, ...] = ("video/mp4",)
    cost: str | None = None


@dataclass(frozen=True, slots=True)
class VideoRequest:
    prompt: str
    seconds: int
    resolution: str
    aspect: str
    start: ReferenceImage | None = None
    end: ReferenceImage | None = None
    references: tuple[ReferenceImage, ...] = ()


@dataclass(frozen=True, slots=True)
class GeneratedVideo:
    data: bytes
    usage: str | None = None


class VideoProvider(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def model(self) -> str: ...

    @property
    def capabilities(self) -> VideoCapabilities: ...

    async def generate(self, request: VideoRequest) -> GeneratedVideo: ...


def failure(response: httpx.Response) -> AIProviderError:
    if response.status_code == 429:
        return AIProviderError(
            "ai_quota_exceeded",
            "The video provider refused: this API key has no video quota left",
        )
    return AIProviderError(
        "ai_provider_unavailable",
        f"The video provider returned an error ({response.status_code})",
    )


class GeminiVideoProvider:
    """Gemini Omni through the Interactions API (ai.google.dev/gemini-api/docs/omni)."""

    name = "gemini"
    capabilities = VideoCapabilities(
        text_to_video=True,
        image_to_video=True,
        end_frame=True,
        references=6,
        min_seconds=3,
        max_seconds=15,
        end_frame_max_seconds=10,
        resolutions=("360p", "720p", "1080p"),
        aspects=("16:9", "9:16"),
        negative_prompt=False,
        video_editing=False,
    )

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_s: float = 600,
        poll_s: float = 5,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._headers = {"x-goog-api-key": api_key}
        self.model = model
        self._timeout_s = timeout_s
        self._poll_s = poll_s
        self._transport = transport

    async def generate(self, request: VideoRequest) -> GeneratedVideo:
        images = [
            i
            for i in (request.start, request.end, *request.references)
            if i is not None
        ]
        roles = []
        if request.start:
            roles.append("Image 1 is the exact first frame.")
        if request.end:
            roles.append(f"Image {len(roles) + 1} is the exact last frame.")
        if request.references:
            roles.append(
                "The remaining images are identity and style references, not frames."
            )
        body = {
            "model": self.model,
            "input": [
                *(
                    {
                        "type": "image",
                        "data": base64.b64encode(i.data).decode(),
                        "mime_type": i.content_type,
                    }
                    for i in images
                ),
                {"type": "text", "text": " ".join([*roles, request.prompt])},
            ],
            "response_format": {
                "type": "video",
                "duration": f"{request.seconds}s",
                "resolution": request.resolution,
                "aspect_ratio": request.aspect,
                "delivery": "uri",
            },
        }
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout_s, transport=self._transport
            ) as client:
                response = await client.post(
                    f"https://{HOST}/v1beta/interactions",
                    headers=self._headers,
                    json=body,
                )
                if response.status_code != 200:
                    raise failure(response)
                payload = response.json()
                video = self._output(payload)
                usage = payload.get("usage") or {}
                tokens = usage.get("total_tokens")
                if video.get("data"):
                    data = base64.b64decode(video["data"], validate=True)
                else:
                    data = await self._download(client, video["uri"])
        except httpx.HTTPError as exc:
            raise AIProviderError(
                "ai_provider_unavailable", "The video provider could not be reached"
            ) from exc
        except (ValueError, KeyError, AttributeError, TypeError, binascii.Error) as exc:
            raise AIProviderError(
                "ai_output_invalid", "The video provider returned unreadable data"
            ) from exc
        if data[4:8] != b"ftyp" or len(data) > MAX_VIDEO:
            raise AIProviderError(
                "ai_output_invalid", "The video provider returned an unusable file"
            )
        return GeneratedVideo(data, f"{tokens} tokens" if tokens else None)

    @staticmethod
    def _output(payload: dict[str, Any]) -> dict[str, Any]:
        for step in reversed(payload.get("steps") or []):
            for part in step.get("content") or []:
                if step.get("type") == "model_output" and part.get("type") == "video":
                    return dict(part)
        if payload.get("output_video"):
            return dict(payload["output_video"])
        raise AIProviderError(
            "ai_output_blocked", "The video provider returned no video"
        )

    async def _download(self, client: httpx.AsyncClient, uri: str) -> bytes:
        parts = urlsplit(uri if "://" in uri else f"https://{HOST}/v1beta/{uri}")
        # The key is sent with this request, so never follow a foreign host.
        if parts.scheme != "https" or parts.hostname != HOST:
            raise ValueError("Unexpected download host")
        name = parts.path.split("/files/", 1)[1].split(":", 1)[0]
        base = f"https://{HOST}/v1beta/files/{name}"
        for _ in range(int(self._timeout_s / max(self._poll_s, 0.01)) or 1):
            status = await client.get(base, headers=self._headers)
            if status.status_code != 200:
                raise failure(status)
            state = status.json().get("state")
            if state == "ACTIVE":
                break
            if state == "FAILED":
                raise AIProviderError(
                    "ai_output_invalid", "The provider could not finish this video"
                )
            await asyncio.sleep(self._poll_s)
        else:
            raise AIProviderError(
                "ai_provider_unavailable", "The provider took too long to finish"
            )
        result = await client.get(
            f"{base}:download",
            params={"alt": "media"},
            headers=self._headers,
            follow_redirects=False,
        )
        if result.is_redirect:
            # Redirect targets are pre-signed; drop the key before following.
            result = await client.get(result.headers["location"], follow_redirects=True)
        if result.status_code != 200:
            raise failure(result)
        return result.content


def build_video_provider(settings: Settings) -> VideoProvider | None:
    key = settings.gemini_api_key
    if settings.ai_default_provider != "gemini" or key is None:
        return None
    return GeminiVideoProvider(
        api_key=key.get_secret_value().strip(), model=settings.gemini_video_model
    )
