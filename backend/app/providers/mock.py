from __future__ import annotations

import asyncio
import random
from collections.abc import Callable
from typing import Any, Literal

from app.providers.errors import (
    ProviderRateLimitError,
    ProviderTimeoutError,
)
from app.providers.types import LLMRequest, LLMResponse, LLMUsage, ToolCall

FaultType = Literal["rate_limit_once", "malformed_json", "timeout", "infinite_loop"]
RuleFn = Callable[[LLMRequest, int], LLMResponse]


class MockLLMProvider:
    """Deterministic, scriptable LLM provider for tests, CI, and load testing."""

    def __init__(
        self,
        model: str = "mock-agent-v1",
        scripted_responses: list[LLMResponse] | None = None,
        rule_fn: RuleFn | None = None,
        base_latency_ms: int = 0,
        jitter_ms: int = 0,
        fault: FaultType | None = None,
    ) -> None:
        self._model = model
        self._queue: list[LLMResponse] = list(scripted_responses or [])
        self._rule_fn = rule_fn
        self._base_latency_ms = base_latency_ms
        self._jitter_ms = jitter_ms
        self._fault = fault
        self._call_count = 0
        self._fault_triggered = False

    @property
    def provider_name(self) -> str:
        return "mock"

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def call_count(self) -> int:
        return self._call_count

    async def complete(self, req: LLMRequest) -> LLMResponse:
        self._call_count += 1

        if self._base_latency_ms > 0 or self._jitter_ms > 0:
            delay_ms = self._base_latency_ms + (
                random.randint(0, self._jitter_ms) if self._jitter_ms > 0 else 0
            )
            await asyncio.sleep(delay_ms / 1000.0)

        if self._fault == "timeout":
            raise ProviderTimeoutError("MockLLMProvider simulated timeout")

        if self._fault == "rate_limit_once" and not self._fault_triggered:
            self._fault_triggered = True
            raise ProviderRateLimitError("MockLLMProvider simulated 429 rate limit")

        if self._fault == "malformed_json":
            return LLMResponse(
                content=None,
                tool_calls=[
                    ToolCall(
                        id=f"mock_tc_{self._call_count}",
                        name="sql_query",
                        arguments_raw="{bad json: ",
                        arguments_dict=None,
                        parse_error="Malformed JSON in tool arguments",
                    )
                ],
                finish_reason="tool_calls",
                usage=LLMUsage(prompt_tokens=50, completion_tokens=15, total_tokens=65),
                latency_ms=self._base_latency_ms,
                provider=self.provider_name,
                model=self._model,
            )

        if self._fault == "infinite_loop":
            return LLMResponse(
                content=None,
                tool_calls=[
                    ToolCall(
                        id=f"mock_loop_{self._call_count}",
                        name="save_note",
                        arguments_raw='{"key": "loop", "content": "repeating"}',
                        arguments_dict={"key": "loop", "content": "repeating"},
                    )
                ],
                finish_reason="tool_calls",
                usage=LLMUsage(prompt_tokens=40, completion_tokens=20, total_tokens=60),
                latency_ms=self._base_latency_ms,
                provider=self.provider_name,
                model=self._model,
            )

        if self._rule_fn is not None:
            return self._rule_fn(req, self._call_count)

        if self._queue:
            return self._queue.pop(0)

        return LLMResponse(
            content="Mock final answer.",
            tool_calls=[],
            finish_reason="stop",
            usage=LLMUsage(prompt_tokens=20, completion_tokens=10, total_tokens=30),
            latency_ms=self._base_latency_ms,
            provider=self.provider_name,
            model=self._model,
            raw_response={"mock": True, "call_count": self._call_count},
        )

    @staticmethod
    def make_tool_response(
        tool_name: str,
        arguments: dict[str, Any],
        call_id: str = "tc_1",
        tokens: tuple[int, int] = (40, 20),
    ) -> LLMResponse:
        import json

        return LLMResponse(
            content=None,
            tool_calls=[
                ToolCall(
                    id=call_id,
                    name=tool_name,
                    arguments_raw=json.dumps(arguments),
                    arguments_dict=arguments,
                )
            ],
            finish_reason="tool_calls",
            usage=LLMUsage(
                prompt_tokens=tokens[0],
                completion_tokens=tokens[1],
                total_tokens=tokens[0] + tokens[1],
            ),
            provider="mock",
            model="mock-agent-v1",
        )

    @staticmethod
    def make_text_response(text: str, tokens: tuple[int, int] = (30, 15)) -> LLMResponse:
        return LLMResponse(
            content=text,
            tool_calls=[],
            finish_reason="stop",
            usage=LLMUsage(
                prompt_tokens=tokens[0],
                completion_tokens=tokens[1],
                total_tokens=tokens[0] + tokens[1],
            ),
            provider="mock",
            model="mock-agent-v1",
        )
