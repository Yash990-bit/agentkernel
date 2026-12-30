from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ToolCall(BaseModel):
    """Normalized tool call emitted by an LLM provider."""

    id: str
    name: str
    arguments_raw: str
    arguments_dict: dict[str, Any] | None = None
    parse_error: str | None = None


class ToolDefinition(BaseModel):
    """Normalized JSON-Schema tool definition sent to the provider."""

    name: str
    description: str
    parameters: dict[str, Any]


class Message(BaseModel):
    """Normalized conversation message."""

    role: Literal["system", "user", "assistant", "tool"]
    content: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[ToolCall] | None = None
    name: str | None = None
    provenance: Literal["trusted_system", "trusted_user", "untrusted_external"] = (
        "trusted_system"
    )


class LLMUsage(BaseModel):
    """Token usage counters for a single LLM call."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class LLMRequest(BaseModel):
    """Provider-agnostic LLM completion request."""

    messages: list[Message]
    tools: list[ToolDefinition] = Field(default_factory=list)
    temperature: float = 0.0
    max_tokens: int = 2048
    timeout_sec: float = 60.0


class LLMResponse(BaseModel):
    """Normalized LLM completion response."""

    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    finish_reason: str = "stop"
    usage: LLMUsage = Field(default_factory=LLMUsage)
    latency_ms: int = 0
    raw_response: dict[str, Any] = Field(default_factory=dict)
    provider: str
    model: str
