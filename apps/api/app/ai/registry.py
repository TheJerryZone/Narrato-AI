from app.ai.provider import LLMProvider


class AIProviderNotConfiguredError(LookupError):
    def __init__(self, name: str) -> None:
        self.name = name
        super().__init__(f"AI provider is not configured: {name}")


class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, LLMProvider] = {}

    def register(self, provider: LLMProvider) -> None:
        if provider.name in self._providers:
            raise ValueError(f"AI provider is already registered: {provider.name}")
        self._providers[provider.name] = provider

    def get(self, name: str) -> LLMProvider:
        try:
            return self._providers[name]
        except KeyError as exc:
            raise AIProviderNotConfiguredError(name) from exc

    def configured_names(self) -> tuple[str, ...]:
        return tuple(sorted(self._providers))
