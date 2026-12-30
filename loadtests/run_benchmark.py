from __future__ import annotations

import asyncio
import statistics
import sys
import time
from pathlib import Path

import httpx

_REPO_ROOT = Path(__file__).resolve().parents[1]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from tests.test_runtime_loop import InMemoryStore, _make_session_factory  # noqa: E402

from app.api.deps import AppContainer, set_container  # noqa: E402
from app.main import create_app  # noqa: E402
from app.providers.mock import MockLLMProvider  # noqa: E402
from app.providers.types import LLMRequest, LLMResponse  # noqa: E402
from app.tools.registry import ToolRegistry  # noqa: E402
from app.tools.types import RiskLevel, ToolContext, ToolResult, ToolSpec  # noqa: E402


async def main() -> None:
    store = InMemoryStore()
    reg = ToolRegistry()

    async def noop_tool(args: dict[str, str], _ctx: ToolContext) -> ToolResult:
        return ToolResult(success=True, display_text=f"ok:{args.get('x', '')}")

    reg.register(
        ToolSpec(
            name="bench_tool",
            description="Lightweight benchmark tool",
            input_schema={
                "type": "object",
                "properties": {"x": {"type": "string"}},
                "required": ["x"],
                "additionalProperties": False,
            },
            risk_level=RiskLevel.LOW,
            handler=noop_tool,
        )
    )

    def thirty_step_rule(_req: LLMRequest, call_num: int) -> LLMResponse:
        if call_num < 30:
            return MockLLMProvider.make_tool_response(
                "bench_tool", {"x": f"step-{call_num}"}, call_id=f"c{call_num}"
            )
        return MockLLMProvider.make_text_response("30-step benchmark complete.")

    container = AppContainer(
        session_factory=_make_session_factory(store),
        registry=reg,
        provider_factory=lambda _p, _m: MockLLMProvider(rule_fn=thirty_step_rule),
    )
    set_container(container)
    app = create_app()
    headers = {"Authorization": "Bearer dev-local-token"}

    async def run_one(client: httpx.AsyncClient, idx: int) -> tuple[float, str, int]:
        t0 = time.monotonic()
        r_post = await client.post(
            "/api/v1/runs",
            headers=headers,
            json={
                "task": f"30-step benchmark {idx}",
                "provider": "mock",
                "model": "mock-agent-v1",
                "step_budget": 30,
                "token_budget": 60000,
                "time_budget_sec": 180,
            },
        )
        assert r_post.status_code == 202
        run_id = r_post.json()["run_id"]
        while True:
            await asyncio.sleep(0.02)
            r_get = await client.get(f"/api/v1/runs/{run_id}", headers=headers)
            data = r_get.json()
            if data["status"] in ("COMPLETED", "FAILED", "BUDGET_EXCEEDED"):
                return (time.monotonic() - t0) * 1000, data["status"], data["steps_used"]

    transport = httpx.ASGITransport(app=app)
    t_start = time.monotonic()
    async with httpx.AsyncClient(transport=transport, base_url="http://bench") as client:
        results = await asyncio.gather(*(run_one(client, i) for i in range(10)))
    total_ms = (time.monotonic() - t_start) * 1000

    durations = sorted(r[0] for r in results)
    completed = sum(1 for r in results if r[1] == "COMPLETED" and r[2] == 30)
    p50 = statistics.median(durations)
    p95 = durations[int(0.95 * len(durations)) - 1]
    print(
        f"Benchmark: 10 concurrent 30-step runs -> {completed}/10 COMPLETED (30 steps), "
        f"wall={total_ms:.1f}ms, p50={p50:.1f}ms, p95={p95:.1f}ms, max={durations[-1]:.1f}ms"
    )


if __name__ == "__main__":
    asyncio.run(main())
