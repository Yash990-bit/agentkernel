from __future__ import annotations

from app.core.config import Settings, get_settings
from app.providers.base import LLMProvider
from app.providers.mock import MockLLMProvider
from app.providers.ollama import OllamaProvider
from app.providers.openai_compat import OpenAICompatibleProvider


def create_provider(
    provider_name: str | None = None,
    model: str | None = None,
    settings: Settings | None = None,
) -> LLMProvider:
    """Resolve and instantiate an LLMProvider from name or environment settings."""
    cfg = settings or get_settings()
    name = (provider_name or cfg.LLM_PROVIDER).lower()
    target_model = model or cfg.LLM_MODEL

    if name == "mock":
        return MockLLMProvider(model=target_model)
    if name in ("openai_compat", "openai_compatible"):
        return OpenAICompatibleProvider(
            base_url=cfg.LLM_BASE_URL,
            api_key=cfg.LLM_API_KEY,
            model=target_model,
        )
    if name == "ollama":
        return OllamaProvider(
            base_url=cfg.LLM_BASE_URL,
            model=target_model,
        )

    raise ValueError(f"Unsupported LLM provider: {name!r}")
