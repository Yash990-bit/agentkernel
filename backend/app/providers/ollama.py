from __future__ import annotations

import json
import time
import uuid
from typing import Any

import httpx

from app.providers.errors import ProviderBadResponseError, ProviderTimeoutError
from app.providers.openai_compat import _map_tool, _redact_dict
from app.providers.types import LLMRequest, LLMResponse, LLMUsage, Message, ToolCall


def _map_ollama_message(msg: Message) -> dict[str, Any]:
    payload: dict[str, Any] = {"role": msg.role, "content": msg.content or ""}
    if msg.tool_calls:
        payload["tool_calls"] = [
            {
                "function": {
                    "name": tc.name,
                    "arguments": tc.arguments_dict
                    if tc.arguments_dict is not None
                    else tc.arguments_raw,
                }
            }
            for tc in msg.tool_calls
        ]
    return payload


class OllamaProvider:
    """Raw HTTP client for local Ollama /api/chat with tool calling."""

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "qwen2.5:7b-instruct",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        if self._base_url.endswith("/v1"):
            self._base_url = self._base_url[:-3]
        self._model = model
        self._transport = transport

    @property
    def provider_name(self) -> str:
        return "ollama"

    @property
    def model_name(self) -> str:
        return self._model

    async def complete(self, req: LLMRequest) -> LLMResponse:
        url = f"{self._base_url}/api/chat"
        body: dict[str, Any] = {
            "model": self._model,
            "messages": [_map_ollama_message(m) for m in req.messages],
            "stream": False,
            "options": {"temperature": req.temperature, "num_predict": req.max_tokens},
        }
        if req.tools:
            body["tools"] = [_map_tool(t) for t in req.tools]

        start = time.monotonic()
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(req.timeout_sec),
            transport=self._transport,
        ) as client:
            try:
                resp = await client.post(url, json=body)
            except httpx.TimeoutException as exc:
                raise ProviderTimeoutError(f"Ollama request timed out: {exc}") from exc
            except httpx.HTTPError as exc:
                raise ProviderBadResponseError(
                    f"Ollama server unreachable at {self._base_url}: {exc}"
                ) from exc

        if resp.status_code >= 400:
            raise ProviderBadResponseError(
                f"Ollama error (HTTP {resp.status_code}): {resp.text[:300]}"
            )

        try:
            data = resp.json()
        except ValueError as exc:
            raise ProviderBadResponseError("Ollama returned non-JSON body") from exc

        latency_ms = int((time.monotonic() - start) * 1000)
        message = data.get("message") or {}
        content = message.get("content") or None

        tool_calls: list[ToolCall] = []
        for raw_tc in message.get("tool_calls") or []:
            fn = raw_tc.get("function") or {}
            name = str(fn.get("name", ""))
            args = fn.get("arguments")
            if isinstance(args, dict):
                args_raw = json.dumps(args)
                args_dict: dict[str, Any] | None = args
                parse_error: str | None = None
            else:
                args_raw = str(args)
                args_dict = None
                parse_error = "Ollama tool arguments were not a JSON object"
            tool_calls.append(
                ToolCall(
                    id=f"ollama_{uuid.uuid4().hex[:12]}",
                    name=name,
                    arguments_raw=args_raw,
                    arguments_dict=args_dict,
                    parse_error=parse_error,
                )
            )

        p_tok = int(data.get("prompt_eval_count") or 0)
        c_tok = int(data.get("eval_count") or 0)
        usage = LLMUsage(
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=p_tok + c_tok,
        )

        return LLMResponse(
            content=content,
            tool_calls=tool_calls,
            finish_reason="tool_calls" if tool_calls else str(data.get("done_reason") or "stop"),
            usage=usage,
            latency_ms=latency_ms,
            raw_response=_redact_dict(data),
            provider=self.provider_name,
            model=self._model,
        )
