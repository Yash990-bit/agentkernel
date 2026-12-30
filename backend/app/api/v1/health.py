from __future__ import annotations

from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from sqlalchemy import text

from app.api.deps import get_container
from app.db.session import DemoROSessionLocal

router = APIRouter(tags=["health"])

RUNS_TOTAL = Counter("x2_runs_total", "Total agent runs started", ["status"])
RUNS_ACTIVE = Gauge("x2_runs_active", "Currently active agent runs")
RUN_DURATION_SEC = Histogram("x2_run_duration_seconds", "Agent run duration in seconds")
TOKENS_CONSUMED = Counter("x2_tokens_consumed_total", "Total LLM tokens consumed", ["kind"])
TOOL_CALLS_TOTAL = Counter("x2_tool_calls_total", "Total tool calls", ["tool_name", "status"])
POLICY_BLOCKED_TOTAL = Counter("x2_policy_blocked_total", "Blocked policy decisions", ["rule_id"])
COMPACTION_TOTAL = Counter("x2_context_compactions_total", "Total context compactions")


@router.get("/health/live")
async def health_live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
async def health_ready() -> dict[str, object]:
    container = get_container()
    runtime_ok = False
    demo_ok = False
    try:
        async with container.session_factory() as s:
            await s.execute(text("SELECT 1"))
            runtime_ok = True
    except Exception:
        runtime_ok = False

    try:
        async with DemoROSessionLocal() as s:
            await s.execute(text("SELECT 1"))
            demo_ok = True
    except Exception:
        demo_ok = False

    return {
        "status": "ready" if (runtime_ok and demo_ok) else "degraded",
        "runtime_db": runtime_ok,
        "demo_db": demo_ok,
        "active_runs": container.coordinator.active_count,
    }


@router.get("/metrics")
async def metrics() -> Response:
    RUNS_ACTIVE.set(get_container().coordinator.active_count)
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
