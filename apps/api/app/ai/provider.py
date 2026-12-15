from typing import Protocol

from app.ai.types import CompletionRequest, CompletionResult


class LLMProvider(Protocol):
    @property
    def name(self) -> str: ...

    async def complete(self, request: CompletionRequest) -> CompletionResult: ...
