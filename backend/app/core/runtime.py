from __future__ import annotations

import asyncio
import enum
import hashlib
import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel
from sqlalchemy import select

from app.core.budgets import BudgetExceededError, BudgetExceededReason, BudgetTracker, RunBudget
from app.core.context import CompactionReport, ContextManager
from app.core.events import RunEventBus
from app.core.loop_detector import LoopDetector
from app.core.state import validate_transition
from app.db.models import (
    Approval,
    ApprovalStatus,
    Provenance,
    Run,
    RunStatus,
    RunStep,
    StepType,
    ToolPayloadBlob,
)
from app.providers.base import LLMProvider
from app.providers.types import LLMRequest, Message, ToolCall
from app.tools.registry import ToolRegistry
from app.tools.types import ToolContext, ToolSpec

DEFAULT_SYSTEM_PROMPT = (
    "You are X2, a helpful, precise AI agent. Use the provided tools to answer the user's "
    "request accurately. Never fabricate tool outputs or system permissions."
)


class PolicyAction(enum.StrEnum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"


class PolicyDecision(BaseModel):
    action: PolicyAction
    rule_id: str = "ALLOW_SAFE"
    reason: str = ""
    risk_level: str = "LOW"


class PolicyEngineProtocol(Protocol):
    """Stubbed interface for Step 10 PolicyEngine."""

    def evaluate(
        self,
        tool_spec: ToolSpec,
        args: dict[str, Any],
        taint_state: bool,
    ) -> PolicyDecision: ...


class DefaultPolicyEngine:
    """Minimal default policy engine until Step 10."""

    def evaluate(
        self,
        tool_spec: ToolSpec,
        args: dict[str, Any],
        taint_state: bool,
    ) -> PolicyDecision:
        if tool_spec.requires_approval:
            return PolicyDecision(
                action=PolicyAction.REQUIRE_APPROVAL,
                reason=f"Tool {tool_spec.name!r} requires human approval.",
                risk_level=tool_spec.risk_level.value,
            )
        return PolicyDecision(action=PolicyAction.ALLOW, risk_level=tool_spec.risk_level.value)


class ContextManagerProtocol(Protocol):
    """Interface for ContextManager."""

    def build_messages(
        self,
        system_prompt: str,
        steps: list[RunStep],
        extra_hints: list[str] | None = None,
        *,
        run: Run | None = None,
        notes: list[Any] | None = None,
        tool_specs: list[Any] | None = None,
    ) -> tuple[list[Message], CompactionReport]: ...


class DefaultContextManager:
    """Minimal context builder until Step 6."""

    def build_messages(
        self,
        system_prompt: str,
        steps: list[RunStep],
        extra_hints: list[str] | None = None,
    ) -> list[Message]:
        messages: list[Message] = [
            Message(role="system", content=system_prompt, provenance="trusted_system")
        ]
        for step in steps:
            if step.step_type == StepType.USER_INPUT:
                messages.append(
                    Message(
                        role="user",
                        content=step.content_text or "",
                        provenance="trusted_user",
                    )
                )
            elif step.step_type == StepType.LLM_CALL:
                raw_tcs = (step.raw_payload or {}).get("tool_calls") or []
                tcs = [ToolCall(**tc) for tc in raw_tcs] if raw_tcs else None
                messages.append(
                    Message(
                        role="assistant",
                        content=step.content_text,
                        tool_calls=tcs,
                        provenance="trusted_system",
                    )
                )
            elif step.step_type == StepType.TOOL_RESULT:
                prov = (
                    "untrusted_external"
                    if step.provenance == Provenance.UNTRUSTED_EXTERNAL
                    else "trusted_system"
                )
                messages.append(
                    Message(
                        role="tool",
                        content=step.content_text or "",
                        tool_call_id=step.tool_call_id,
                        name=step.tool_name,
                        provenance=prov,
                    )
                )
        for hint in extra_hints or []:
            messages.append(Message(role="system", content=hint, provenance="trusted_system"))
        return messages


SessionFactory = Callable[[], AbstractAsyncContextManager[Any]]


class AgentRuntime:
    """Hand-built async ReAct-style Agent Runtime Engine (ADR-001)."""

    def __init__(
        self,
        provider: LLMProvider,
        registry: ToolRegistry,
        session_factory: SessionFactory,
        context_manager: ContextManagerProtocol | None = None,
        policy_engine: PolicyEngineProtocol | None = None,
        event_bus: RunEventBus | None = None,
        workspace_root: Path | None = None,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    ) -> None:
        self._provider = provider
        self._registry = registry
        self._session_factory = session_factory
        self._context_manager: ContextManagerProtocol = context_manager or ContextManager()
        if policy_engine is None:
            from app.security.policy import PolicyEngine

            self._policy_engine: PolicyEngineProtocol = PolicyEngine()
        else:
            self._policy_engine = policy_engine
        self._event_bus = event_bus or RunEventBus()
        self._workspace_root = workspace_root or Path("/tmp/agentkernel_workspaces")
        self._system_prompt = system_prompt
        self._run_locks: dict[str, asyncio.Lock] = {}

    def _get_lock(self, run_id: uuid.UUID) -> asyncio.Lock:
        key = str(run_id)
        if key not in self._run_locks:
            self._run_locks[key] = asyncio.Lock()
        return self._run_locks[key]

    async def _emit(self, run_id: uuid.UUID, event_type: str, data: dict[str, Any]) -> None:
        await self._event_bus.publish(
            str(run_id),
            {"type": event_type, "run_id": str(run_id), **data},
        )

    async def _append_step(
        self,
        session: Any,
        run: Run,
        step_number: int,
        step_type: StepType,
        *,
        content_text: str | None = None,
        raw_payload: dict[str, Any] | None = None,
        tool_name: str | None = None,
        tool_call_id: str | None = None,
        provenance: Provenance = Provenance.TRUSTED_SYSTEM,
        is_truncated: bool = False,
        full_payload_ref: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        latency_ms: int = 0,
        status: str = "OK",
    ) -> RunStep:
        step = RunStep(
            id=uuid.uuid4(),
            run_id=run.id,
            step_number=step_number,
            step_type=step_type,
            content_text=content_text,
            raw_payload=raw_payload,
            tool_name=tool_name,
            tool_call_id=tool_call_id,
            provenance=provenance,
            is_truncated=is_truncated,
            full_payload_ref=full_payload_ref,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
            status=status,
        )
        session.add(step)
        await session.flush()
        await self._emit(
            run.id,
            "step",
            {
                "step_id": str(step.id),
                "step_number": step_number,
                "step_type": step_type.value,
                "tool_name": tool_name,
                "status": status,
            },
        )
        return step

    async def run(
        self,
        run_id: uuid.UUID,
        abort_event: asyncio.Event | None = None,
    ) -> RunStatus:
        """Execute the step-by-step agent loop until terminal state or approval pause."""
        lock = self._get_lock(run_id)
        if lock.locked():
            raise RuntimeError(f"Run {run_id} is already executing")

        async with lock:
            return await self._execute_loop(run_id, abort_event=abort_event)

    async def resume_after_approval(
        self,
        run_id: uuid.UUID,
        approval_id: uuid.UUID,
        abort_event: asyncio.Event | None = None,
    ) -> RunStatus:
        """Resume a run paused in AWAITING_APPROVAL after human decision."""
        lock = self._get_lock(run_id)
        if lock.locked():
            raise RuntimeError(f"Run {run_id} is already executing")

        async with lock:
            async with self._session_factory() as session:
                run = await session.get(Run, run_id)
                approval = await session.get(Approval, approval_id)
                if run is None or approval is None:
                    raise ValueError("Run or Approval not found")
                if run.status != RunStatus.AWAITING_APPROVAL:
                    raise ValueError(f"Run is not AWAITING_APPROVAL (status={run.status.value})")
                if approval.status == ApprovalStatus.PENDING:
                    raise ValueError("Approval is still PENDING")

                steps_result = await session.execute(
                    select(RunStep)
                    .where(RunStep.run_id == run.id)
                    .order_by(RunStep.step_number)
                )
                steps = list(steps_result.scalars().all())
                next_step_num = (steps[-1].step_number + 1) if steps else 1

                await self._append_step(
                    session,
                    run,
                    next_step_num,
                    StepType.APPROVAL_DECISION,
                    content_text=f"Approval {approval.status.value} by {approval.reviewer or 'system'}",
                    raw_payload={
                        "approval_id": str(approval.id),
                        "status": approval.status.value,
                        "reviewer": approval.reviewer,
                    },
                    tool_name=approval.tool_name,
                )
                next_step_num += 1

                if approval.status in (ApprovalStatus.REJECTED, ApprovalStatus.EXPIRED):
                    await self._append_step(
                        session,
                        run,
                        next_step_num,
                        StepType.TOOL_RESULT,
                        content_text=f"Tool {approval.tool_name!r} was {approval.status.value} by reviewer.",
                        tool_name=approval.tool_name,
                        status="DENIED",
                    )
                else:
                    # Execute the approved tool
                    ctx = ToolContext(
                        run_id=str(run.id),
                        workspace_dir=self._workspace_root / str(run.id),
                        db_session=session,
                        remaining_time_sec=float(run.time_budget_sec),
                        taint_state=run.taint_state,
                        abort_event=abort_event,
                    )
                    res = await self._registry.execute(
                        approval.tool_name, approval.validated_args, ctx
                    )
                    await self._append_step(
                        session,
                        run,
                        next_step_num,
                        StepType.TOOL_RESULT,
                        content_text=res.display_text,
                        tool_name=approval.tool_name,
                        provenance=res.provenance,
                        status="OK" if res.success else (res.error_code or "ERROR"),
                    )

                validate_transition(run.status, RunStatus.RUNNING)
                run.status = RunStatus.RUNNING
                await session.commit()

            return await self._execute_loop(run_id, abort_event=abort_event)

    async def _execute_loop(
        self,
        run_id: uuid.UUID,
        abort_event: asyncio.Event | None = None,
    ) -> RunStatus:
        last_step_id: uuid.UUID | None = None
        budget = RunBudget()
        tracker = BudgetTracker(budget)
        loop_detector = LoopDetector(max_identical_calls=budget.max_identical_calls)
        extra_hints: list[str] = []

        try:
            async with self._session_factory() as session:
                run = await session.get(Run, run_id)
                if run is None:
                    raise ValueError(f"Run {run_id} not found")

                validate_transition(run.status, RunStatus.RUNNING)
                run.status = RunStatus.RUNNING
                if run.started_at is None:
                    run.started_at = datetime.now(UTC)
                if not run.system_prompt_hash:
                    run.system_prompt_hash = hashlib.sha256(
                        self._system_prompt.encode("utf-8")
                    ).hexdigest()

                budget = RunBudget(
                    max_steps=run.step_budget,
                    max_total_tokens=run.token_budget,
                    max_wall_time_sec=float(run.time_budget_sec),
                )
                tracker = BudgetTracker(budget)
                tracker.steps_used = run.steps_used
                tracker.prompt_tokens = run.prompt_tokens
                tracker.completion_tokens = run.completion_tokens
                tracker.total_tokens = run.total_tokens
                loop_detector = LoopDetector(max_identical_calls=budget.max_identical_calls)

                steps_res = await session.execute(
                    select(RunStep)
                    .where(RunStep.run_id == run.id)
                    .order_by(RunStep.step_number)
                )
                steps = list(steps_res.scalars().all())
                step_num = (steps[-1].step_number + 1) if steps else 1

                if not steps:
                    s1 = await self._append_step(
                        session,
                        run,
                        step_num,
                        StepType.SYSTEM_POLICY,
                        content_text=self._system_prompt,
                        provenance=Provenance.TRUSTED_SYSTEM,
                    )
                    steps.append(s1)
                    step_num += 1
                    s2 = await self._append_step(
                        session,
                        run,
                        step_num,
                        StepType.USER_INPUT,
                        content_text=run.task,
                        provenance=Provenance.TRUSTED_USER,
                    )
                    steps.append(s2)
                    step_num += 1

                await session.commit()

                # Main ReAct loop
                while True:
                    # 1. Check cancellation
                    await session.refresh(run)
                    if (abort_event and abort_event.is_set()) or run.status == RunStatus.CANCELLED:
                        validate_transition(run.status, RunStatus.CANCELLED)
                        run.status = RunStatus.CANCELLED
                        run.finished_at = datetime.now(UTC)
                        await session.commit()
                        await self._emit(run.id, "status", {"status": RunStatus.CANCELLED.value})
                        return RunStatus.CANCELLED

                    # 2. Check budgets before LLM call
                    tracker.check_can_proceed()

                    # 3. Build context & call LLM
                    tool_defs = self._registry.export_for_llm()
                    messages, compaction = self._context_manager.build_messages(
                        self._system_prompt,
                        steps,
                        extra_hints=extra_hints,
                        run=run,
                        tool_specs=tool_defs,
                    )
                    extra_hints.clear()
                    if compaction.compacted:
                        comp_step = await self._append_step(
                            session,
                            run,
                            step_num,
                            StepType.CONTEXT_COMPACTION,
                            content_text=(
                                f"Compacted {compaction.turns_compacted} turns: "
                                f"{compaction.tokens_before} -> {compaction.tokens_after} tokens"
                            ),
                            raw_payload={
                                "tokens_before": compaction.tokens_before,
                                "tokens_after": compaction.tokens_after,
                                "turns_compacted": compaction.turns_compacted,
                                "blob_refs": compaction.blob_refs,
                            },
                        )
                        steps.append(comp_step)
                        step_num += 1

                    llm_req = LLMRequest(
                        messages=messages,
                        tools=tool_defs,
                        timeout_sec=max(1.0, tracker.remaining_wall_time_sec),
                    )
                    resp = await self._provider.complete(llm_req)

                    tracker.record_step()
                    tracker.record_llm_usage(resp.usage.prompt_tokens, resp.usage.completion_tokens)
                    run.steps_used = tracker.steps_used
                    run.prompt_tokens = tracker.prompt_tokens
                    run.completion_tokens = tracker.completion_tokens
                    run.total_tokens = tracker.total_tokens

                    llm_step = await self._append_step(
                        session,
                        run,
                        step_num,
                        StepType.LLM_CALL,
                        content_text=resp.content,
                        raw_payload={
                            "finish_reason": resp.finish_reason,
                            "tool_calls": [tc.model_dump() for tc in resp.tool_calls],
                        },
                        prompt_tokens=resp.usage.prompt_tokens,
                        completion_tokens=resp.usage.completion_tokens,
                        latency_ms=resp.latency_ms,
                    )
                    steps.append(llm_step)
                    last_step_id = llm_step.id
                    step_num += 1
                    await session.commit()

                    # 4. If no tool calls -> finalize
                    if not resp.tool_calls:
                        final_step = await self._append_step(
                            session,
                            run,
                            step_num,
                            StepType.FINAL_ANSWER,
                            content_text=resp.content or "",
                        )
                        last_step_id = final_step.id
                        validate_transition(run.status, RunStatus.COMPLETED)
                        run.status = RunStatus.COMPLETED
                        run.final_answer = resp.content or ""
                        run.finished_at = datetime.now(UTC)
                        await session.commit()
                        await self._emit(run.id, "status", {"status": RunStatus.COMPLETED.value})
                        return RunStatus.COMPLETED

                    # 5. Execute tool calls sequentially
                    for tc in resp.tool_calls:
                        tracker.check_can_proceed()

                        tc_step = await self._append_step(
                            session,
                            run,
                            step_num,
                            StepType.TOOL_CALL,
                            content_text=tc.arguments_raw,
                            tool_name=tc.name,
                            tool_call_id=tc.id,
                        )
                        steps.append(tc_step)
                        last_step_id = tc_step.id
                        step_num += 1

                        # Loop detection
                        is_loop, hint = loop_detector.record_and_check(
                            tc.name, tc.arguments_dict or tc.arguments_raw
                        )
                        if hint:
                            extra_hints.append(hint)
                        if is_loop:
                            raise BudgetExceededError(
                                BudgetExceededReason.LOOP_DETECTED,
                                f"Loop detected on tool {tc.name!r}",
                            )

                        # Policy check if tool exists and args parsed
                        spec = self._registry.get(tc.name)
                        if spec is not None and tc.arguments_dict is not None:
                            decision = self._policy_engine.evaluate(
                                spec, tc.arguments_dict, run.taint_state
                            )
                            if decision.action == PolicyAction.DENY:
                                pol_step = await self._append_step(
                                    session,
                                    run,
                                    step_num,
                                    StepType.POLICY_DECISION,
                                    content_text=decision.reason,
                                    tool_name=tc.name,
                                    status="DENIED",
                                )
                                steps.append(pol_step)
                                step_num += 1
                                res_step = await self._append_step(
                                    session,
                                    run,
                                    step_num,
                                    StepType.TOOL_RESULT,
                                    content_text=f"Policy denied tool {tc.name!r}: {decision.reason}",
                                    tool_name=tc.name,
                                    tool_call_id=tc.id,
                                    status="DENIED",
                                )
                                steps.append(res_step)
                                step_num += 1
                                tracker.record_tool_outcome(False)
                                continue

                            if decision.action == PolicyAction.REQUIRE_APPROVAL:
                                approval = Approval(
                                    id=uuid.uuid4(),
                                    run_id=run.id,
                                    step_id=tc_step.id,
                                    tool_name=tc.name,
                                    validated_args=tc.arguments_dict,
                                    risk_level=decision.risk_level,
                                    trigger_reason=decision.reason,
                                    taint_context={"taint_state": run.taint_state},
                                    status=ApprovalStatus.PENDING,
                                    expires_at=datetime.now(UTC) + timedelta(minutes=15),
                                )
                                session.add(approval)
                                await session.flush()

                                await self._append_step(
                                    session,
                                    run,
                                    step_num,
                                    StepType.APPROVAL_REQUEST,
                                    content_text=decision.reason,
                                    raw_payload={"approval_id": str(approval.id)},
                                    tool_name=tc.name,
                                    tool_call_id=tc.id,
                                )
                                validate_transition(run.status, RunStatus.AWAITING_APPROVAL)
                                run.status = RunStatus.AWAITING_APPROVAL
                                await session.commit()
                                await self._emit(
                                    run.id,
                                    "approval_required",
                                    {"approval_id": str(approval.id), "tool_name": tc.name},
                                )
                                return RunStatus.AWAITING_APPROVAL

                        # Execute tool
                        ctx = ToolContext(
                            run_id=str(run.id),
                            workspace_dir=self._workspace_root / str(run.id),
                            db_session=session,
                            remaining_time_sec=tracker.remaining_wall_time_sec,
                            taint_state=run.taint_state,
                            abort_event=abort_event,
                        )
                        result = await self._registry.execute(tc.name, tc.arguments_raw, ctx)
                        tracker.record_tool_outcome(result.success)

                        from app.security.sanitizer import detect_prompt_injection, redact_secrets

                        safe_display = redact_secrets(result.display_text)
                        blob_ref: str | None = None
                        if result.is_truncated and result.full_output is not None:
                            safe_full = redact_secrets(result.full_output)
                            blob = ToolPayloadBlob(
                                id=uuid.uuid4(),
                                run_id=run.id,
                                step_id=tc_step.id,
                                media_type="text/plain",
                                byte_size=len(safe_full.encode("utf-8")),
                                full_content=safe_full,
                            )
                            session.add(blob)
                            await session.flush()
                            blob_ref = str(blob.id)

                        if result.provenance == Provenance.UNTRUSTED_EXTERNAL:
                            run.taint_state = True
                            reasons = list(run.taint_reasons or [])
                            inj_hits = detect_prompt_injection(safe_display)
                            reasons.append(
                                {"tool": tc.name, "step": step_num, "injection_hits": inj_hits}
                            )
                            run.taint_reasons = reasons

                        res_step = await self._append_step(
                            session,
                            run,
                            step_num,
                            StepType.TOOL_RESULT,
                            content_text=safe_display,
                            tool_name=tc.name,
                            tool_call_id=tc.id,
                            provenance=result.provenance,
                            is_truncated=result.is_truncated,
                            full_payload_ref=blob_ref,
                            latency_ms=result.latency_ms,
                            status="OK" if result.success else (result.error_code or "ERROR"),
                        )
                        steps.append(res_step)
                        last_step_id = res_step.id
                        step_num += 1
                        await session.commit()

        except BudgetExceededError as exc:
            return await self._record_terminal_failure(
                run_id,
                RunStatus.TIMED_OUT
                if exc.reason == BudgetExceededReason.TIME_LIMIT
                else RunStatus.BUDGET_EXCEEDED,
                exc.message,
                last_step_id,
            )
        except Exception as exc:
            return await self._record_terminal_failure(
                run_id,
                RunStatus.FAILED,
                str(exc),
                last_step_id,
            )

    async def _record_terminal_failure(
        self,
        run_id: uuid.UUID,
        target_status: RunStatus,
        error_message: str,
        last_step_id: uuid.UUID | None,
    ) -> RunStatus:
        async with self._session_factory() as session:
            run = await session.get(Run, run_id)
            if run is None:
                return target_status

            from app.security.sanitizer import redact_secrets

            safe_err = redact_secrets(error_message)
            steps_res = await session.execute(
                select(RunStep).where(RunStep.run_id == run.id).order_by(RunStep.step_number)
            )
            steps = list(steps_res.scalars().all())
            next_num = (steps[-1].step_number + 1) if steps else 1

            err_step = await self._append_step(
                session,
                run,
                next_num,
                StepType.ERROR,
                content_text=safe_err,
                status=target_status.value,
            )
            validate_transition(run.status, target_status)
            run.status = target_status
            run.error_message = safe_err
            run.failed_step_id = last_step_id or err_step.id
            run.finished_at = datetime.now(UTC)
            await session.commit()
            await self._emit(run.id, "status", {"status": target_status.value, "error": safe_err})
            return target_status
