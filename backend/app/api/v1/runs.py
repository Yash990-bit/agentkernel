from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.api.auth import require_api_key
from app.api.deps import get_container
from app.api.v1.health import RUNS_TOTAL
from app.core.runtime import AgentRuntime
from app.db.models import Approval, Run, RunStatus, RunStep, SavedNote, ToolPayloadBlob
from app.security.sanitizer import redact_secrets

router = APIRouter(prefix="/api/v1/runs", tags=["runs"], dependencies=[Depends(require_api_key)])


class CreateRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: str = Field(min_length=1, max_length=16000)
    provider: str = "mock"
    model: str = "mock-agent-v1"
    step_budget: int = Field(default=30, ge=1, le=100)
    token_budget: int = Field(default=60000, ge=100, le=500000)
    time_budget_sec: int = Field(default=180, ge=5, le=1800)


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def create_run(req: CreateRunRequest) -> dict[str, Any]:
    container = get_container()
    run_id = uuid.uuid4()

    async with container.session_factory() as session:
        run = Run(
            id=run_id,
            status=RunStatus.PENDING,
            task=req.task,
            system_prompt_hash="",
            provider=req.provider,
            model=req.model,
            step_budget=req.step_budget,
            token_budget=req.token_budget,
            time_budget_sec=req.time_budget_sec,
            steps_used=0,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            taint_state=False,
            taint_reasons=[],
            config_snapshot=container.registry.export_snapshot(),
        )
        session.add(run)
        await session.commit()

    provider = container.provider_factory(req.provider, req.model)
    runtime = AgentRuntime(
        provider=provider,
        registry=container.registry,
        session_factory=container.session_factory,
        event_bus=container.event_bus,
    )
    abort_ev = container.coordinator.get_abort_event(run_id)
    container.coordinator.submit(run_id, runtime.run(run_id, abort_event=abort_ev))
    RUNS_TOTAL.labels(status="started").inc()
    return {"run_id": str(run_id), "status": RunStatus.PENDING.value}


@router.get("")
async def list_runs(
    status_filter: RunStatus | None = Query(default=None, alias="status"),  # noqa: B008
    provider: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    container = get_container()
    async with container.session_factory() as session:
        stmt = select(Run).order_by(Run.created_at.desc()).limit(limit).offset(offset)
        if status_filter is not None:
            stmt = stmt.where(Run.status == status_filter)
        if provider is not None:
            stmt = stmt.where(Run.provider == provider)
        res = await session.execute(stmt)
        runs = list(res.scalars().all())

    return {
        "runs": [
            {
                "run_id": str(r.id),
                "status": r.status.value,
                "task": r.task,
                "provider": r.provider,
                "model": r.model,
                "steps_used": r.steps_used,
                "total_tokens": r.total_tokens,
                "taint_state": r.taint_state,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs
        ]
    }


@router.get("/{run_id}")
async def get_run(run_id: uuid.UUID) -> dict[str, Any]:
    container = get_container()
    async with container.session_factory() as session:
        run = await session.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found")
        return {
            "run_id": str(run.id),
            "status": run.status.value,
            "task": run.task,
            "provider": run.provider,
            "model": run.model,
            "step_budget": run.step_budget,
            "token_budget": run.token_budget,
            "time_budget_sec": run.time_budget_sec,
            "steps_used": run.steps_used,
            "prompt_tokens": run.prompt_tokens,
            "completion_tokens": run.completion_tokens,
            "total_tokens": run.total_tokens,
            "taint_state": run.taint_state,
            "taint_reasons": run.taint_reasons,
            "failed_step_id": str(run.failed_step_id) if run.failed_step_id else None,
            "error_message": run.error_message,
            "final_answer": run.final_answer,
        }


@router.post("/{run_id}/cancel")
async def cancel_run(run_id: uuid.UUID) -> dict[str, str]:
    container = get_container()
    container.coordinator.cancel(run_id)
    return {"run_id": str(run_id), "status": "cancel_requested"}


@router.get("/{run_id}/trace")
async def get_run_trace(run_id: uuid.UUID) -> dict[str, Any]:
    container = get_container()
    async with container.session_factory() as session:
        run = await session.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found")
        steps_res = await session.execute(
            select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.step_number)
        )
        notes_res = await session.execute(select(SavedNote).where(SavedNote.run_id == run_id))
        app_res = await session.execute(select(Approval).where(Approval.run_id == run_id))

        return {
            "run_id": str(run.id),
            "status": run.status.value,
            "steps": [
                {
                    "id": str(s.id),
                    "step_number": s.step_number,
                    "step_type": s.step_type.value,
                    "tool_name": s.tool_name,
                    "provenance": s.provenance.value,
                    "content_text": s.content_text,
                    "is_truncated": s.is_truncated,
                    "full_payload_ref": s.full_payload_ref,
                    "status": s.status,
                    "latency_ms": s.latency_ms,
                }
                for s in steps_res.scalars().all()
            ],
            "notes": [
                {"key": n.note_key, "content": n.content, "provenance": n.provenance.value}
                for n in notes_res.scalars().all()
            ],
            "approvals": [
                {
                    "id": str(a.id),
                    "tool_name": a.tool_name,
                    "status": a.status.value,
                    "risk_level": a.risk_level,
                }
                for a in app_res.scalars().all()
            ],
        }


@router.get("/{run_id}/blobs/{blob_id}")
async def get_blob(run_id: uuid.UUID, blob_id: uuid.UUID) -> dict[str, Any]:
    container = get_container()
    async with container.session_factory() as session:
        blob = await session.get(ToolPayloadBlob, blob_id)
        if blob is None or blob.run_id != run_id:
            raise HTTPException(status_code=404, detail="Blob not found")
        return {
            "id": str(blob.id),
            "media_type": blob.media_type,
            "byte_size": blob.byte_size,
            "full_content": blob.full_content,
        }


@router.get("/{run_id}/stream")
async def stream_run(
    run_id: uuid.UUID,
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
) -> StreamingResponse:
    container = get_container()
    queue = container.event_bus.subscribe(str(run_id))

    async def _gen() -> AsyncGenerator[str, None]:
        ev_counter = 0
        try:
            # Replay existing steps if any
            async with container.session_factory() as session:
                run = await session.get(Run, run_id)
                res = await session.execute(
                    select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.step_number)
                )
                for s in res.scalars().all():
                    ev_counter = max(ev_counter, s.step_number)
                    if last_event_id and str(s.step_number) <= last_event_id:
                        continue
                    ev = {
                        "type": "step",
                        "step_number": s.step_number,
                        "step_type": s.step_type.value,
                        "status": s.status,
                    }
                    yield f"id: {s.step_number}\ndata: {redact_secrets(json.dumps(ev))}\n\n"
                if run is not None and run.status in (
                    RunStatus.COMPLETED,
                    RunStatus.FAILED,
                    RunStatus.BUDGET_EXCEEDED,
                    RunStatus.CANCELLED,
                    RunStatus.TIMED_OUT,
                ):
                    ev_counter += 1
                    done_ev = {"type": "status", "status": run.status.value}
                    yield f"id: {ev_counter}\ndata: {redact_secrets(json.dumps(done_ev))}\n\n"
                    return

            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    ev_counter += 1
                    yield f"id: {ev_counter}\ndata: {redact_secrets(json.dumps(event))}\n\n"
                    if event.get("type") == "status" and event.get("status") in (
                        "COMPLETED",
                        "FAILED",
                        "BUDGET_EXCEEDED",
                        "CANCELLED",
                        "TIMED_OUT",
                    ):
                        break
                except TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            container.event_bus.unsubscribe(str(run_id), queue)

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
