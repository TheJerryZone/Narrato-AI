"""Google Gemini LLM provider implementation."""

import base64
from typing import Any

import httpx

from app.ai.types import AIProviderError, CompletionRequest, CompletionResult


def _sanitize_gemini_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Strip JSON Schema keys not supported by Gemini's responseSchema subset."""
    defs = schema.get("$defs") or {}

    def _clean(node: Any) -> Any:
        if isinstance(node, list):
            return [_clean(item) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            ref = node["$ref"]
            name = ref.rsplit("/", 1)[-1]
            if name in defs:
                return _clean(defs[name])
        cleaned: dict[str, Any] = {}
        for key, value in node.items():
            if key in ("$defs", "additionalProperties", "title", "default"):
                continue
            if key == "anyOf" and isinstance(value, list):
                non_null = [v for v in value if v != {"type": "null"}]
                if len(non_null) == 1:
                    merged = _clean(non_null[0])
                    if isinstance(merged, dict):
                        merged["nullable"] = True
                        return merged
                continue
            if key == "properties" and isinstance(value, dict):
                cleaned[key] = {name: _clean(sub) for name, sub in value.items()}
                continue
            cleaned[key] = _clean(value)
        return cleaned

    result = _clean(schema)
    assert isinstance(result, dict)
    return result


class GeminiProvider:
    vision = True

    def __init__(
        self,
        *,
        api_key: str,
        default_model: str = "gemini-3.5-flash-lite",
        timeout_s: float = 60.0,
    ) -> None:
        self._api_key = api_key
        self._default_model = default_model
        self._timeout_s = timeout_s

    @property
    def name(self) -> str:
        return "gemini"

    @property
    def default_model(self) -> str:
        return self._default_model

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        model = request.model or self._default_model
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )
        contents: list[dict[str, Any]] = [
            {
                "role": "model" if msg.role == "assistant" else "user",
                "parts": [{"text": msg.content}],
            }
            for msg in request.messages
        ]
        for data in request.images:
            contents[-1]["parts"].append(
                {
                    "inlineData": {
                        "mimeType": "image/jpeg",
                        "data": base64.b64encode(data).decode(),
                    }
                }
            )
        gen_config: dict[str, Any] = {}
        if request.temperature is not None:
            gen_config["temperature"] = request.temperature
        if request.max_tokens is not None:
            gen_config["maxOutputTokens"] = request.max_tokens
        if request.response_mime_type == "application/json":
            gen_config["responseMimeType"] = "application/json"
            if request.response_schema is not None:
                gen_config["responseSchema"] = _sanitize_gemini_schema(
                    request.response_schema
                )

        body: dict[str, Any] = {"contents": contents, "generationConfig": gen_config}
        if request.system:
            body["systemInstruction"] = {"parts": [{"text": request.system}]}

        try:
            async with httpx.AsyncClient(timeout=self._timeout_s) as client:
                response = await client.post(
                    url,
                    headers={"x-goog-api-key": self._api_key},
                    json=body,
                )
        except (httpx.TimeoutException, httpx.HTTPError) as exc:
            raise AIProviderError(
                "ai_provider_unavailable", "AI provider request failed"
            ) from exc

        if response.status_code >= 500 or response.status_code == 429:
            raise AIProviderError(
                "ai_provider_unavailable",
                f"AI provider unavailable ({response.status_code})",
            )
        if response.status_code >= 400:
            raise AIProviderError(
                "ai_provider_rejected",
                f"AI provider rejected request ({response.status_code})",
            )

        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise AIProviderError(
                "ai_output_blocked", "AI provider returned no candidates"
            )
        candidate = candidates[0]
        finish_reason = candidate.get("finishReason")
        if finish_reason in ("SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT"):
            raise AIProviderError(
                "ai_output_blocked", f"AI output blocked ({finish_reason})"
            )
        parts = (candidate.get("content") or {}).get("parts") or []
        text_chunks = [part.get("text", "") for part in parts if isinstance(part, dict)]
        content = "".join(text_chunks).strip()
        if not content:
            raise AIProviderError(
                "ai_output_blocked", "AI provider returned empty text"
            )

        usage = data.get("usageMetadata") or {}
        return CompletionResult(
            content=content,
            provider=self.name,
            model=model,
            input_tokens=usage.get("promptTokenCount"),
            output_tokens=usage.get("candidatesTokenCount"),
        )
