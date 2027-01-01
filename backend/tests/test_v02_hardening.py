from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from tests.test_context_and_notes import _make_synthetic_run_and_steps
from tests.test_runtime_loop import (
    FakeAsyncSession,
    InMemoryStore,
    _make_run,
    _make_session_factory,
)

from app.core.approvals import ApprovalConflictError, ApprovalService
from app.core.budgets import BudgetExceededError, BudgetExceededReason, BudgetTracker, RunBudget
from app.core.context import ContextConfig, ContextManager, TokenEstimator
from app.core.runtime import AgentRuntime
from app.db.models import ApprovalStatus, RunStatus
from app.providers.mock import MockLLMProvider
from app.tools.registry import ToolRegistry
from app.tools.types import RiskLevel, ToolContext, ToolResult, ToolSpec


def test_repeated_error_limit_and_offline_token_estimator() -> None:
    tracker = BudgetTracker(RunBudget(max_consecutive_tool_errors=2))
    tracker.record_tool_outcome(False)
    tracker.record_tool_outcome(False)
    with pytest.raises(BudgetExceededError) as exc:
        tracker.check_can_proceed()
    assert exc.value.reason == BudgetExceededReason.REPEATED_ERROR_LIMIT

    est = TokenEstimator(encoding_name="nonexistent_encoding_offline_fallback")
    assert est._enc is None
    assert est.count_text("hello world") >= 1


def test_context_level3_hard_drop() -> None:
    run, steps = _make_synthetic_run_and_steps(num_turns=20)
    cfg = ContextConfig(
        max_context_tokens=900,
        reserve_for_output_tokens=200,
        compact_threshold_ratio=0.5,
        recent_turns_to_keep=2,
        max_single_tool_output_chars=100,
    )
    cm = ContextManager(config=cfg)
    _msgs, report = cm.build_messages("Sys", steps, run=run)
    assert report.compacted is True
    assert report.turns_compacted >= 15


async def test_rejected_approval_resume_and_expiry_sweep() -> None:
    store = InMemoryStore()
    run = _make_run(store)
    reg = ToolRegistry()

    async def danger(_a: dict[str, Any], _c: ToolContext) -> ToolResult:
        return ToolResult(success=True, display_text="EXECUTED")

    reg.register(
        ToolSpec(
            name="danger_tool",
            description="danger",
            input_schema={"type": "object", "properties": {}, "additionalProperties": False},
            risk_level=RiskLevel.HIGH,
            requires_approval=True,
            handler=danger,
        )
    )
    provider = MockLLMProvider(
        scripted_responses=[
            MockLLMProvider.make_tool_response("danger_tool", {}, call_id="c1"),
            MockLLMProvider.make_text_response("Understood, skipped."),
        ]
    )
    rt = AgentRuntime(provider, reg, _make_session_factory(store))
    assert await rt.run(run.id) == RunStatus.AWAITING_APPROVAL

    app = next(iter(store.approvals.values()))
    app.status = ApprovalStatus.REJECTED
    app.reviewer = "alice"
    assert await rt.resume_after_approval(run.id, app.id) == RunStatus.COMPLETED
    assert run.final_answer == "Understood, skipped."

    # Expiry check
    svc = ApprovalService()
    session = FakeAsyncSession(store)
    run2 = _make_run(store)
    run2.status = RunStatus.RUNNING
    app2 = await svc.create_request(session, run2, uuid.uuid4(), "danger_tool", {}, "HIGH", "test")
    app2.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    with pytest.raises(ApprovalConflictError):
        await svc.decide(session, app2.id, ApprovalStatus.APPROVED, "alice")
