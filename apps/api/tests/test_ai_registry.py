import pytest

from app.ai.provider import LLMProvider
from app.ai.registry import AIProviderNotConfiguredError, ProviderRegistry
from app.ai.types import CompletionRequest, CompletionResult, Message


class FakeProvider:
    @property
    def name(self) -> str:
        return "fake"

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        return CompletionResult(
            content=request.messages[0].content,
            provider=self.name,
            model="test-model",
        )


def test_unconfigured_provider_raises() -> None:
    registry = ProviderRegistry()

    with pytest.raises(AIProviderNotConfiguredError):
        registry.get("missing")


@pytest.mark.asyncio
async def test_provider_registers_and_completes() -> None:
    provider: LLMProvider = FakeProvider()
    registry = ProviderRegistry()
    registry.register(provider)

    result = await registry.get("fake").complete(
        CompletionRequest(messages=(Message("user", "Hi"),))
    )

    assert registry.configured_names() == ("fake",)
    assert result.content == "Hi"
    assert result.provider == "fake"
