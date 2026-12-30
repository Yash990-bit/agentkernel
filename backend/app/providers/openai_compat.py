from __future__ import annotations

import asyncio
import json
import random
import time
from typing import Any

import httpx

from app.providers.errors import (
    ProviderAuthError,
    ProviderBadResponseError,
    ProviderRateLimitError,
    ProviderTimeoutError,
)
from app.providers.types import (
    LLMRequest,
    LLMResponse,
    LLMUsage,
    Message,
    ToolCall,
    ToolDefinition,
)

_SENSITIVE_KEYS = {"api_key", "authorization", "token", "secret", "password"}


def _redact_dict(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            k: ("***REDACTED***" if k.lower() in _SENSITIVE_KEYS else _redact_dict(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [_redact_dict(item) for item in obj]
    return obj


def _estimate_tokens(text: str | None) -> int:
    if not text:
        return 0
    return max(1, len(text) // 4)


def _map_message(msg: Message) -> dict[str, Any]:
    payload: dict[str, Any] = {"role": msg.role}
    if msg.content is not None:
        payload["content"] = msg.content
    if msg.tool_call_id is not None:
        payload["tool_call_id"] = msg.tool_call_id
    if msg.name is not None:
        payload["name"] = msg.name
    if msg.tool_calls:
        payload["tool_calls"] = [
            {
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.name, "arguments": tc.arguments_raw},
            }
            for tc in msg.tool_calls
        ]
    return payload


def _map_tool(tool: ToolDefinition) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
        },
    }


def _parse_tool_call(raw_tc: dict[str, Any]) -> ToolCall:
    tc_id = str(raw_tc.get("id", ""))
    fn = raw_tc.get("function") or {}
    name = str(fn.get("name", ""))
    args_raw = fn.get("arguments", "{}")
    if not isinstance(args_raw, str):
        args_raw = json.dumps(args_raw)

    args_dict: dict[str, Any] | None = None
    parse_error: str | None = None
    try:
        parsed = json.loads(args_raw)
        if isinstance(parsed, dict):
            args_dict = parsed
        else:
            parse_error = f"Expected JSON object for tool arguments, got {type(parsed).__name__}"
    except json.JSONDecodeError as exc:
        parse_error = f"Malformed JSON in tool arguments: {exc.msg}"

    return ToolCall(
        id=tc_id,
        name=name,
        arguments_raw=args_raw,
        arguments_dict=args_dict,
        parse_error=parse_error,
    )


class OpenAICompatibleProvider:
    """Raw HTTP client for OpenAI-compatible /v1/chat/completions endpoints."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        max_retries: int = 3,
        base_backoff_sec: float = 0.5,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model = model
        self._max_retries = max_retries
        self._base_backoff_sec = base_backoff_sec
        self._transport = transport

    def __repr__(self) -> str:
        return (
            f"OpenAICompatibleProvider(base_url={self._base_url!r}, "
            f"model={self._model!r}, api_key='***REDACTED***')"
        )

    @property
    def provider_name(self) -> str:
        return "openai_compat"

    @property
    def model_name(self) -> str:
        return self._model

    async def complete(self, req: LLMRequest) -> LLMResponse:
        url = f"{self._base_url}/chat/completions"
        if not self._base_url.endswith("/v1"):
            url = f"{self._base_url}/v1/chat/completions"

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        body: dict[str, Any] = {
            "model": self._model,
            "messages": [_map_message(m) for m in req.messages],
            "temperature": req.temperature,
            "max_tokens": req.max_tokens,
        }
        if req.tools:
            body["tools"] = [_map_tool(t) for t in req.tools]
            body["tool_choice"] = "auto"

        start = time.monotonic()
        last_exc: Exception | None = None

        async with httpx.AsyncClient(
            timeout=httpx.Timeout(req.timeout_sec),
            transport=self._transport,
        ) as client:
            for attempt in range(self._max_retries + 1):
                try:
                    resp = await client.post(url, headers=headers, json=body)
                except httpx.TimeoutException as exc:
                    last_exc = ProviderTimeoutError(f"Provider request timed out: {exc}")
                    if attempt < self._max_retries:
                        await self._sleep_backoff(attempt)
                        continue
                    raise last_exc from exc
                except httpx.HTTPError as exc:
                    last_exc = ProviderBadResponseError(f"HTTP transport error: {exc}")
                    if attempt < self._max_retries:
                        await self._sleep_backoff(attempt)
                        continue
                    raise last_exc from exc

                if resp.status_code in (401, 403):
                    raise ProviderAuthError(
                        f"Provider authentication failed (HTTP {resp.status_code})"
                    )
                if resp.status_code == 429:
                    last_exc = ProviderRateLimitError("Provider rate limit exceeded (HTTP 429)")
                    if attempt < self._max_retries:
                        await self._sleep_backoff(attempt)
                        continue
                    raise last_exc
                if resp.status_code >= 500:
                    last_exc = ProviderBadResponseError(
                        f"Provider server error (HTTP {resp.status_code})"
                    )
                    if attempt < self._max_retries:
                        await self._sleep_backoff(attempt)
                        continue
                    raise last_exc
                if resp.status_code >= 400:
                    raise ProviderBadResponseError(
                        f"Provider client error (HTTP {resp.status_code}): {resp.text[:300]}"
                    )

                try:
                    data = resp.json()
                except ValueError as exc:
                    raise ProviderBadResponseError("Provider returned non-JSON body") from exc

                latency_ms = int((time.monotonic() - start) * 1000)
                return self._parse_response(data, req, latency_ms)

        assert last_exc is not None
        raise last_exc

    async def _sleep_backoff(self, attempt: int) -> None:
        jitter = random.uniform(0.0, 0.25)
        delay = self._base_backoff_sec * (2**attempt) + jitter
        await asyncio.sleep(delay)

    def _parse_response(
        self, data: dict[str, Any], req: LLMRequest, latency_ms: int
    ) -> LLMResponse:
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ProviderBadResponseError("Provider response missing 'choices'")

        choice = choices[0]
        message = choice.get("message") or {}
        content = message.get("content")
        finish_reason = str(choice.get("finish_reason") or "stop")
        raw_tool_calls = message.get("tool_calls") or []
        tool_calls = [_parse_tool_call(tc) for tc in raw_tool_calls]

        usage_raw = data.get("usage")
        if isinstance(usage_raw, dict) and "total_tokens" in usage_raw:
            usage = LLMUsage(
                prompt_tokens=int(usage_raw.get("prompt_tokens", 0)),
                completion_tokens=int(usage_raw.get("completion_tokens", 0)),
                total_tokens=int(usage_raw.get("total_tokens", 0)),
            )
        else:
            p_tok = sum(_estimate_tokens(m.content) for m in req.messages)
            c_tok = _estimate_tokens(content) + sum(
                _estimate_tokens(tc.arguments_raw) for tc in tool_calls
            )
            usage = LLMUsage(
                prompt_tokens=p_tok,
                completion_tokens=c_tok,
                total_tokens=p_tok + c_tok,
            )

        return LLMResponse(
            content=content,
            tool_calls=tool_calls,
            finish_reason=finish_reason,
            usage=usage,
            latency_ms=latency_ms,
            raw_response=_redact_dict(data),
            provider=self.provider_name,
            model=self._model,
        )
