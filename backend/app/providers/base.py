from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.providers.types import LLMRequest, LLMResponse


@runtime_checkable
class LLMProvider(Protocol):
    """Abstract protocol for raw-wire LLM providers."""

    @property
    def provider_name(self) -> str: ...

    @property
    def model_name(self) -> str: ...

    async def complete(self, req: LLMRequest) -> LLMResponse: ...
