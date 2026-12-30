from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select

from app.core.events import RunEventBus
from app.core.state import validate_transition
from app.db.models import Approval, ApprovalStatus, Run, RunStatus


class ApprovalConflictError(ValueError):
    """Raised when an approval has already been decided or expired."""


class ApprovalService:
    """Human-in-the-loop approval gate with atomic race-free decisions."""

    def __init__(self, event_bus: RunEventBus | None = None) -> None:
        self._event_bus = event_bus or RunEventBus()
        self._decide_locks: dict[uuid.UUID, asyncio.Lock] = {}

    def _get_lock(self, approval_id: uuid.UUID) -> asyncio.Lock:
        if approval_id not in self._decide_locks:
            self._decide_locks[approval_id] = asyncio.Lock()
        return self._decide_locks[approval_id]

    async def create_request(
        self,
        session: Any,
        run: Run,
        step_id: uuid.UUID,
        tool_name: str,
        validated_args: dict[str, Any],
        risk_level: str,
        trigger_reason: str,
        ttl_minutes: int = 30,
    ) -> Approval:
        approval = Approval(
            id=uuid.uuid4(),
            run_id=run.id,
            step_id=step_id,
            tool_name=tool_name,
            validated_args=validated_args,
            risk_level=risk_level,
            trigger_reason=trigger_reason,
            taint_context={"taint_state": run.taint_state},
            status=ApprovalStatus.PENDING,
            expires_at=datetime.now(UTC) + timedelta(minutes=ttl_minutes),
        )
        session.add(approval)
        await session.flush()
        validate_transition(run.status, RunStatus.AWAITING_APPROVAL)
        run.status = RunStatus.AWAITING_APPROVAL
        await self._event_bus.publish(
            str(run.id),
            {
                "type": "approval_required",
                "run_id": str(run.id),
                "approval_id": str(approval.id),
                "tool_name": tool_name,
            },
        )
        return approval

    async def decide(
        self,
        session: Any,
        approval_id: uuid.UUID,
        decision: ApprovalStatus,
        reviewer: str,
        note: str | None = None,
    ) -> Approval:
        if decision not in (ApprovalStatus.APPROVED, ApprovalStatus.REJECTED):
            raise ValueError(f"Invalid decision: {decision}")

        async with self._get_lock(approval_id):
            approval = await session.get(Approval, approval_id)
            if approval is None:
                raise ValueError(f"Approval {approval_id} not found")
            if approval.status != ApprovalStatus.PENDING:
                raise ApprovalConflictError(
                    f"Approval {approval_id} is already {approval.status.value}"
                )
            if approval.expires_at < datetime.now(UTC):
                approval.status = ApprovalStatus.EXPIRED
                await session.flush()
                raise ApprovalConflictError(f"Approval {approval_id} has expired")

            approval.status = decision
            approval.reviewer = reviewer
            approval.reviewer_note = note
            approval.decided_at = datetime.now(UTC)
            await session.flush()
            assert isinstance(approval, Approval)
            return approval

    async def sweep_expired(self, session: Any) -> int:
        now = datetime.now(UTC)
        res = await session.execute(
            select(Approval).where(
                Approval.status == ApprovalStatus.PENDING,
                Approval.expires_at < now,
            )
        )
        expired = list(res.scalars().all())
        for app in expired:
            app.status = ApprovalStatus.EXPIRED
            app.decided_at = now
        if expired:
            await session.flush()
        return len(expired)
