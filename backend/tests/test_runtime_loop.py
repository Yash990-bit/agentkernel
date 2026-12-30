from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from app.core.runtime import AgentRuntime
from app.db.models import Approval, ApprovalStatus, Provenance, Run, RunStatus, RunStep
from app.providers.mock import MockLLMProvider
from app.providers.types import LLMRequest, LLMResponse
from app.tools.registry import ToolRegistry
from app.tools.types import RiskLevel, ToolContext, ToolResult, ToolSpec


class InMemoryStore:
    """Thread/async-safe in-memory store for testing AgentRuntime without Postgres."""

    def __init__(self) -> None:
        self.runs: dict[uuid.UUID, Run] = {}
        self.steps: dict[uuid.UUID, list[RunStep]] = {}
        self.approvals: dict[uuid.UUID, Approval] = {}


class _FakeScalarResult:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def all(self) -> list[Any]:
        return self._items


class _FakeExecuteResult:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalars(self) -> _FakeScalarResult:
        return _FakeScalarResult(self._items)


class FakeAsyncSession:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    async def get(self, model: type[Any], pk: uuid.UUID) -> Any:
        if model is Run:
            return self._store.runs.get(pk)
        if model is Approval:
            return self._store.approvals.get(pk)
        return None

    def add(self, obj: Any) -> None:
        if isinstance(obj, Run):
            self._store.runs[obj.id] = obj
            self._store.steps.setdefault(obj.id, [])
        elif isinstance(obj, RunStep):
            self._store.steps.setdefault(obj.run_id, []).append(obj)
        elif isinstance(obj, Approval):
            self._store.approvals[obj.id] = obj

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def refresh(self, _obj: Any) -> None:
        return None

    async def execute(self, stmt: Any) -> _FakeExecuteResult:
        entity = None
        if hasattr(stmt, "column_descriptions") and stmt.column_descriptions:
            entity = stmt.column_descriptions[0].get("entity")
        if entity is Run:
            return _FakeExecuteResult(list(self._store.runs.values()))
        if entity is Approval:
            return _FakeExecuteResult(list(self._store.approvals.values()))
        if entity is not None and entity is not RunStep:
            return _FakeExecuteResult([])
        run_id = None
        for crit in getattr(stmt, "_where_criteria", ()):
            right = getattr(crit, "right", None)
            if right is not None and hasattr(right, "value"):
                run_id = right.value
        items = list(self._store.steps.get(run_id, [])) if run_id else []
        items.sort(key=lambda s: s.step_number)
        return _FakeExecuteResult(items)


def _make_session_factory(store: InMemoryStore) -> Any:
    @asynccontextmanager
    async def factory() -> AsyncGenerator[FakeAsyncSession, None]:
        yield FakeAsyncSession(store)

    return factory


def _make_run(
    store: InMemoryStore,
    task: str = "Test task",
    step_budget: int = 30,
    token_budget: int = 60000,
    time_budget_sec: int = 180,
) -> Run:
    run = Run(
        id=uuid.uuid4(),
        status=RunStatus.PENDING,
        task=task,
        system_prompt_hash="",
        provider="mock",
        model="mock-agent-v1",
        step_budget=step_budget,
        token_budget=token_budget,
        time_budget_sec=time_budget_sec,
        steps_used=0,
        prompt_tokens=0,
        completion_tokens=0,
        total_tokens=0,
        taint_state=False,
        taint_reasons=[],
        config_snapshot={},
    )
    store.runs[run.id] = run
    store.steps[run.id] = []
    return run


def _make_registry(require_approval: bool = False) -> ToolRegistry:
    reg = ToolRegistry()

    async def echo(args: dict[str, Any], _ctx: ToolContext) -> ToolResult:
        return ToolResult(success=True, output={"val": args["x"]}, display_text=f"echo:{args['x']}")

    reg.register(
        ToolSpec(
            name="echo",
            description="Echo",
            input_schema={
                "type": "object",
                "properties": {"x": {"type": "string"}},
                "required": ["x"],
                "additionalProperties": False,
            },
            risk_level=RiskLevel.HIGH if require_approval else RiskLevel.LOW,
            requires_approval=require_approval,
            output_provenance=Provenance.TRUSTED_SYSTEM,
            handler=echo,
        )
    )
    return reg


async def test_happy_path_5_steps() -> None:
    store = InMemoryStore()
    run = _make_run(store)
    provider = MockLLMProvider(
        scripted_responses=[
            MockLLMProvider.make_tool_response("echo", {"x": "hello"}, call_id="c1"),
            MockLLMProvider.make_text_response("Done: hello"),
        ]
    )
    runtime = AgentRuntime(provider, _make_registry(), _make_session_factory(store))
    status = await runtime.run(run.id)

    assert status == RunStatus.COMPLETED
    assert run.final_answer == "Done: hello"
    steps = store.steps[run.id]
    assert [s.step_number for s in steps] == list(range(1, len(steps) + 1))
    assert len(steps) == 7  # SYSTEM, USER, LLM, TOOL_CALL, TOOL_RESULT, LLM, FINAL_ANSWER


async def test_30_step_run_within_budget() -> None:
    store = InMemoryStore()
    run = _make_run(store, step_budget=30)

    def rule(_req: LLMRequest, call_num: int) -> LLMResponse:
        if call_num < 15:
            return MockLLMProvider.make_tool_response("echo", {"x": f"step-{call_num}"}, call_id=f"c{call_num}")
        return MockLLMProvider.make_text_response("Completed 15 turns.")

    runtime = AgentRuntime(MockLLMProvider(rule_fn=rule), _make_registry(), _make_session_factory(store))
    status = await runtime.run(run.id)
    assert status == RunStatus.COMPLETED
    assert run.steps_used == 15


async def test_budget_limits_and_loop_detection() -> None:
    # STEP_LIMIT
    store = InMemoryStore()
    run_step = _make_run(store, step_budget=2)
    prov_loop = MockLLMProvider(
        rule_fn=lambda _r, n: MockLLMProvider.make_tool_response("echo", {"x": f"v{n}"}, call_id=f"c{n}")
    )
    rt = AgentRuntime(prov_loop, _make_registry(), _make_session_factory(store))
    assert await rt.run(run_step.id) == RunStatus.BUDGET_EXCEEDED
    assert run_step.failed_step_id is not None

    # TOKEN_LIMIT
    run_tok = _make_run(store, token_budget=50)
    rt2 = AgentRuntime(prov_loop, _make_registry(), _make_session_factory(store))
    assert await rt2.run(run_tok.id) == RunStatus.BUDGET_EXCEEDED
    assert run_tok.failed_step_id is not None

    # TIME_LIMIT
    run_time = _make_run(store, time_budget_sec=0)
    rt3 = AgentRuntime(MockLLMProvider(), _make_registry(), _make_session_factory(store))
    assert await rt3.run(run_time.id) == RunStatus.TIMED_OUT

    # LOOP_DETECTED
    run_dup = _make_run(store, step_budget=30)
    prov_dup = MockLLMProvider(
        rule_fn=lambda _r, n: MockLLMProvider.make_tool_response("echo", {"x": "same"}, call_id=f"c{n}")
    )
    rt4 = AgentRuntime(prov_dup, _make_registry(), _make_session_factory(store))
    assert await rt4.run(run_dup.id) == RunStatus.BUDGET_EXCEEDED
    assert "Loop detected" in (run_dup.error_message or "")


async def test_cancellation_mid_run() -> None:
    store = InMemoryStore()
    run = _make_run(store)
    abort = asyncio.Event()
    abort.set()
    rt = AgentRuntime(MockLLMProvider(), _make_registry(), _make_session_factory(store))
    status = await rt.run(run.id, abort_event=abort)
    assert status == RunStatus.CANCELLED


async def test_approval_pause_and_resume() -> None:
    store = InMemoryStore()
    run = _make_run(store)
    provider = MockLLMProvider(
        scripted_responses=[
            MockLLMProvider.make_tool_response("echo", {"x": "danger"}, call_id="c1"),
            MockLLMProvider.make_text_response("Approved and done."),
        ]
    )
    rt = AgentRuntime(provider, _make_registry(require_approval=True), _make_session_factory(store))
    status = await rt.run(run.id)
    assert status == RunStatus.AWAITING_APPROVAL
    assert len(store.approvals) == 1

    approval = next(iter(store.approvals.values()))
    approval.status = ApprovalStatus.APPROVED
    approval.reviewer = "admin"

    resumed_status = await rt.resume_after_approval(run.id, approval.id)
    assert resumed_status == RunStatus.COMPLETED
    assert run.final_answer == "Approved and done."


async def test_10_concurrent_runs_isolated() -> None:
    store = InMemoryStore()
    runs = [_make_run(store, task=f"Task {i}") for i in range(10)]
    reg = _make_registry()
    factory = _make_session_factory(store)

    async def run_one(r: Run, idx: int) -> RunStatus:
        prov = MockLLMProvider(
            scripted_responses=[
                MockLLMProvider.make_tool_response("echo", {"x": f"r{idx}"}, call_id=f"c{idx}"),
                MockLLMProvider.make_text_response(f"Answer {idx}"),
            ],
            base_latency_ms=5,
        )
        rt = AgentRuntime(prov, reg, factory)
        return await rt.run(r.id)

    statuses = await asyncio.gather(*(run_one(r, i) for i, r in enumerate(runs)))
    assert all(s == RunStatus.COMPLETED for s in statuses)
    for i, r in enumerate(runs):
        assert r.final_answer == f"Answer {i}"
        step_nums = [s.step_number for s in store.steps[r.id]]
        assert step_nums == list(range(1, len(step_nums) + 1))
