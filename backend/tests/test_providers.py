from __future__ import annotations

import json

import httpx
import pytest

from app.providers.errors import (
    ProviderAuthError,
    ProviderRateLimitError,
    ProviderTimeoutError,
)
from app.providers.factory import create_provider
from app.providers.mock import MockLLMProvider
from app.providers.ollama import OllamaProvider
from app.providers.openai_compat import OpenAICompatibleProvider
from app.providers.types import LLMRequest, Message, ToolDefinition


def _sample_request() -> LLMRequest:
    return LLMRequest(
        messages=[Message(role="user", content="How many customers are in US?")],
        tools=[
            ToolDefinition(
                name="sql_query",
                description="Run a read-only SQL query",
                parameters={
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
            )
        ],
    )


async def test_openai_compat_tool_call_and_secret_redaction() -> None:
    secret_key = "sk-super-secret-test-key-12345"

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == f"Bearer {secret_key}"
        body = json.loads(request.content.decode())
        assert body["tools"][0]["function"]["name"] == "sql_query"
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-1",
                "choices": [
                    {
                        "finish_reason": "tool_calls",
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "sql_query",
                                        "arguments": '{"query": "SELECT COUNT(*) FROM customers"}',
                                    },
                                }
                            ],
                        },
                    }
                ],
                "usage": {"prompt_tokens": 25, "completion_tokens": 12, "total_tokens": 37},
                "api_key": secret_key,
            },
        )

    provider = OpenAICompatibleProvider(
        base_url="https://api.example.com/v1",
        api_key=secret_key,
        model="gpt-4o-mini",
        transport=httpx.MockTransport(handler),
    )

    assert secret_key not in repr(provider)
    resp = await provider.complete(_sample_request())
    assert len(resp.tool_calls) == 1
    assert resp.tool_calls[0].name == "sql_query"
    assert resp.tool_calls[0].arguments_dict == {"query": "SELECT COUNT(*) FROM customers"}
    assert resp.usage.total_tokens == 37
    assert resp.raw_response["api_key"] == "***REDACTED***"
    assert secret_key not in json.dumps(resp.raw_response)


async def test_openai_compat_malformed_tool_call_json_preserved() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "tool_calls",
                        "message": {
                            "role": "assistant",
                            "tool_calls": [
                                {
                                    "id": "call_bad",
                                    "type": "function",
                                    "function": {
                                        "name": "sql_query",
                                        "arguments": '{"query": "SELECT *',
                                    },
                                }
                            ],
                        },
                    }
                ]
            },
        )

    provider = OpenAICompatibleProvider(
        base_url="https://api.example.com/v1",
        api_key="sk-test",
        model="gpt-4o-mini",
        transport=httpx.MockTransport(handler),
    )
    resp = await provider.complete(_sample_request())
    assert resp.tool_calls[0].arguments_raw == '{"query": "SELECT *'
    assert resp.tool_calls[0].arguments_dict is None
    assert resp.tool_calls[0].parse_error is not None
    assert resp.usage.total_tokens > 0  # fallback estimate


async def test_openai_compat_429_retry_and_exhaustion() -> None:
    attempts = 0

    def handler_eventual_ok(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return httpx.Response(429, json={"error": "rate_limit"})
        return httpx.Response(
            200,
            json={
                "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "ok"}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12},
            },
        )

    provider = OpenAICompatibleProvider(
        base_url="https://api.example.com/v1",
        api_key="sk-test",
        model="gpt-4o-mini",
        max_retries=3,
        base_backoff_sec=0.01,
        transport=httpx.MockTransport(handler_eventual_ok),
    )
    resp = await provider.complete(_sample_request())
    assert resp.content == "ok"
    assert attempts == 3

    def handler_always_429(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": "rate_limit"})

    provider_fail = OpenAICompatibleProvider(
        base_url="https://api.example.com/v1",
        api_key="sk-test",
        model="gpt-4o-mini",
        max_retries=1,
        base_backoff_sec=0.01,
        transport=httpx.MockTransport(handler_always_429),
    )
    with pytest.raises(ProviderRateLimitError):
        await provider_fail.complete(_sample_request())


async def test_openai_compat_auth_error_never_leaks_key() -> None:
    secret = "sk-never-leak-this-key"

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid_api_key"})

    provider = OpenAICompatibleProvider(
        base_url="https://api.example.com/v1",
        api_key=secret,
        model="gpt-4o-mini",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderAuthError) as exc_info:
        await provider.complete(_sample_request())
    assert secret not in str(exc_info.value)


async def test_ollama_provider_response_and_tokens() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:7b",
                "message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {"function": {"name": "sql_query", "arguments": {"query": "SELECT 1"}}}
                    ],
                },
                "prompt_eval_count": 42,
                "eval_count": 18,
            },
        )

    provider = OllamaProvider(
        base_url="http://localhost:11434",
        model="qwen2.5:7b",
        transport=httpx.MockTransport(handler),
    )
    resp = await provider.complete(_sample_request())
    assert resp.provider == "ollama"
    assert resp.tool_calls[0].name == "sql_query"
    assert resp.tool_calls[0].arguments_dict == {"query": "SELECT 1"}
    assert resp.usage.prompt_tokens == 42
    assert resp.usage.completion_tokens == 18
    assert resp.usage.total_tokens == 60


async def test_mock_provider_scripted_and_faults() -> None:
    mock = MockLLMProvider(
        scripted_responses=[
            MockLLMProvider.make_tool_response("sql_query", {"query": "SELECT 1"}),
            MockLLMProvider.make_text_response("There is 1 result."),
        ]
    )
    r1 = await mock.complete(_sample_request())
    assert r1.tool_calls[0].name == "sql_query"
    r2 = await mock.complete(_sample_request())
    assert r2.content == "There is 1 result."

    mock_rl = MockLLMProvider(fault="rate_limit_once")
    with pytest.raises(ProviderRateLimitError):
        await mock_rl.complete(_sample_request())
    r_ok = await mock_rl.complete(_sample_request())
    assert r_ok.content == "Mock final answer."

    mock_to = MockLLMProvider(fault="timeout")
    with pytest.raises(ProviderTimeoutError):
        await mock_to.complete(_sample_request())

    mock_bad = MockLLMProvider(fault="malformed_json")
    r_bad = await mock_bad.complete(_sample_request())
    assert r_bad.tool_calls[0].parse_error is not None

    assert create_provider("mock").provider_name == "mock"
