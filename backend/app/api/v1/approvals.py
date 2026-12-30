from __future__ import annotations

import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from app.api.auth import require_api_key, require_reviewer
from app.api.deps import get_container
from app.core.approvals import ApprovalConflictError
from app.core.runtime import AgentRuntime
from app.db.models import Approval, ApprovalStatus, Run

router = APIRouter(
    prefix="/api/v1/approvals",
    tags=["approvals"],
    dependencies=[Depends(require_api_key)],
)


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    reviewer: str = "reviewer"
    note: str | None = None


@router.get("/pending")
async def list_pending_approvals() -> dict[str, Any]:
    container = get_container()
    async with container.session_factory() as session:
        res = await session.execute(
            select(Approval)
            .where(Approval.status == ApprovalStatus.PENDING)
            .order_by(Approval.expires_at)
        )
        items = list(res.scalars().all())
    return {
        "approvals": [
            {
                "id": str(a.id),
                "run_id": str(a.run_id),
                "tool_name": a.tool_name,
                "validated_args": a.validated_args,
                "risk_level": a.risk_level,
                "trigger_reason": a.trigger_reason,
                "expires_at": a.expires_at.isoformat() if a.expires_at else None,
            }
            for a in items
        ]
    }


@router.post("/{approval_id}/decision")
async def decide_approval(
    approval_id: uuid.UUID,
    req: ApprovalDecisionRequest,
    _role: str = Depends(require_reviewer),
) -> dict[str, Any]:
    container = get_container()
    target_status = (
        ApprovalStatus.APPROVED if req.decision == "APPROVED" else ApprovalStatus.REJECTED
    )
    async with container.session_factory() as session:
        try:
            approval = await container.approval_service.decide(
                session, approval_id, target_status, req.reviewer, req.note
            )
            run = await session.get(Run, approval.run_id)
            await session.commit()
        except ApprovalConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    if run is not None:
        provider = container.provider_factory(run.provider, run.model)
        runtime = AgentRuntime(
            provider=provider,
            registry=container.registry,
            session_factory=container.session_factory,
            event_bus=container.event_bus,
        )
        abort_ev = container.coordinator.get_abort_event(run.id)
        container.coordinator.submit(
            run.id,
            runtime.resume_after_approval(run.id, approval_id, abort_event=abort_ev),
        )

    return {"approval_id": str(approval_id), "status": target_status.value}
