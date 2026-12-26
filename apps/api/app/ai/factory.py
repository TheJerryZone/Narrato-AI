"""AI provider registry factory and FastAPI dependency."""

from fastapi import Request

from app.ai.gemini import GeminiProvider
from app.ai.provider import LLMProvider
from app.ai.registry import AIProviderNotConfiguredError, ProviderRegistry
from app.core.config import Settings
from app.core.errors import ServiceUnavailableError


def build_ai_registry(settings: Settings) -> ProviderRegistry:
    registry = ProviderRegistry()
    if settings.gemini_api_key and settings.gemini_api_key.get_secret_value().strip():
        registry.register(
            GeminiProvider(
                api_key=settings.gemini_api_key.get_secret_value().strip(),
                default_model=settings.gemini_model,
                timeout_s=settings.ai_request_timeout_s,
            )
        )
    return registry


def get_optional_ai_provider(request: Request) -> LLMProvider | None:
    try:
        return get_ai_provider(request)
    except ServiceUnavailableError:
        return None


def get_ai_provider(request: Request) -> LLMProvider:
    settings: Settings = request.app.state.settings
    registry: ProviderRegistry = request.app.state.ai_registry
    provider_name = settings.ai_default_provider
    if not provider_name:
        raise ServiceUnavailableError(
            "ai_unavailable", "AI generation is not configured on this server"
        )
    try:
        return registry.get(provider_name)
    except AIProviderNotConfiguredError as exc:
        raise ServiceUnavailableError(
            "ai_unavailable", "AI generation is not configured on this server"
        ) from exc
