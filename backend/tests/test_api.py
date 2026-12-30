from __future__ import annotations

import asyncio
import uuid
from typing import Any

import httpx
from tests.test_runtime_loop import InMemoryStore, _make_session_factory

from app.api.deps import AppContainer, set_container
from app.main import create_app
from app.providers.mock import MockLLMProvider
from app.tools.registry import ToolRegistry
from app.tools.types import RiskLevel, ToolContext, ToolResult, ToolSpec


def _setup_test_app() -> tuple[Any, InMemoryStore]:
    store = InMemoryStore()
    reg = ToolRegistry()

    async def danger(_a: dict[str, Any], _c: ToolContext) -> ToolResult:
        return ToolResult(success=True, display_text="DANGER_DONE")

    reg.register(
        ToolSpec(
            name="danger_tool",
            description="Requires approval",
            input_schema={"type": "object", "properties": {}, "additionalProperties": False},
            risk_level=RiskLevel.HIGH,
            requires_approval=True,
            handler=danger,
        )
    )
    container = AppContainer(
        session_factory=_make_session_factory(store),
        registry=reg,
        provider_factory=lambda _p, _m: MockLLMProvider(
            scripted_responses=[MockLLMProvider.make_text_response("Hello from X2")]
        ),
    )
    set_container(container)
    return create_app(), store


async def test_api_auth_runs_trace_metrics_and_openapi() -> None:
    app, _store = _setup_test_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 401 without auth
        r_unauth = await client.get("/api/v1/tools")
        assert r_unauth.status_code == 401

        headers = {"Authorization": "Bearer dev-local-token"}
        r_tools = await client.get("/api/v1/tools", headers=headers)
        assert r_tools.status_code == 200
        assert r_tools.json()["tools"][0]["name"] == "danger_tool"

        # Start run -> 202
        r_post = await client.post(
            "/api/v1/runs",
            headers=headers,
            json={"task": "Say hi", "provider": "mock", "model": "mock-agent-v1"},
        )
        assert r_post.status_code == 202
        run_id = r_post.json()["run_id"]

        await asyncio.sleep(0.05)
        r_get = await client.get(f"/api/v1/runs/{run_id}", headers=headers)
        assert r_get.status_code == 200
        assert r_get.json()["status"] == "COMPLETED"

        r_trace = await client.get(f"/api/v1/runs/{run_id}/trace", headers=headers)
        assert r_trace.status_code == 200
        assert len(r_trace.json()["steps"]) >= 3

        # OpenAPI & Metrics
        r_oa = await client.get("/openapi.json")
        assert r_oa.status_code == 200
        assert "/api/v1/runs" in r_oa.json()["paths"]

        r_metrics = await client.get("/metrics")
        assert r_metrics.status_code == 200
        assert "x2_runs_active" in r_metrics.text


async def test_api_10_concurrent_runs() -> None:
    app, _store = _setup_test_app()
    transport = httpx.ASGITransport(app=app)
    headers = {"Authorization": "Bearer dev-local-token"}
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resps = await asyncio.gather(
            *(
                client.post(
                    "/api/v1/runs",
                    headers=headers,
                    json={"task": f"Concurrent {i}", "provider": "mock", "model": "mock-agent-v1"},
                )
                for i in range(10)
            )
        )
        assert all(r.status_code == 202 for r in resps)
        run_ids = [r.json()["run_id"] for r in resps]
        await asyncio.sleep(0.1)
        for rid in run_ids:
            r = await client.get(f"/api/v1/runs/{uuid.UUID(rid)}", headers=headers)
            assert r.status_code == 200
            assert r.json()["status"] == "COMPLETED"


async def test_api_input_hardening_cancel_and_sse_headers() -> None:
    app, _store = _setup_test_app()
    transport = httpx.ASGITransport(app=app)
    headers = {"Authorization": "Bearer dev-local-token"}
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Reject unknown field (workspace_dir) & oversized step_budget
        r_bad_field = await client.post(
            "/api/v1/runs",
            headers=headers,
            json={"task": "hi", "workspace_dir": "/etc"},
        )
        assert r_bad_field.status_code == 422

        r_bad_budget = await client.post(
            "/api/v1/runs",
            headers=headers,
            json={"task": "hi", "step_budget": 999999},
        )
        assert r_bad_budget.status_code == 422

        # Start run, cancel, and check SSE headers
        r_post = await client.post(
            "/api/v1/runs",
            headers=headers,
            json={"task": "Say hi", "provider": "mock", "model": "mock-agent-v1"},
        )
        assert r_post.status_code == 202
        run_id = r_post.json()["run_id"]
        await asyncio.sleep(0.05)

        r_cancel = await client.post(f"/api/v1/runs/{run_id}/cancel", headers=headers)
        assert r_cancel.status_code == 200

        async with client.stream("GET", f"/api/v1/runs/{run_id}/stream", headers=headers) as resp:
            assert resp.status_code == 200
            assert resp.headers.get("cache-control") == "no-cache"
            assert resp.headers.get("x-accel-buffering") == "no"
