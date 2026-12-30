from __future__ import annotations


class ProviderError(Exception):
    """Base exception for all LLM provider errors."""


class ProviderAuthError(ProviderError):
    """Raised on 401/403 authentication or authorization failures."""


class ProviderRateLimitError(ProviderError):
    """Raised when rate-limited (429) after exhausting retries."""


class ProviderTimeoutError(ProviderError):
    """Raised when an HTTP request to the provider times out."""


class ProviderBadResponseError(ProviderError):
    """Raised on malformed, non-JSON, or unexpected provider responses."""


class MalformedToolCallError(ProviderError):
    """Raised when a tool call payload is structurally invalid."""
