from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select

from app.api.auth import require_api_key
from app.api.deps import get_container
from app.db.models import EvalSuiteRun, EvalTaskResult

router = APIRouter(prefix="/api/v1/evals", tags=["evals"], dependencies=[Depends(require_api_key)])


class RunEvalRequest(BaseModel):
    suite_name: str = "x2-20-task-suite"
    provider: str = "mock"
    model: str = "mock-agent-v1"


@router.get("")
async def list_eval_suites() -> dict[str, Any]:
    container = get_container()
    async with container.session_factory() as session:
        res = await session.execute(select(EvalSuiteRun).order_by(EvalSuiteRun.started_at.desc()))
        suites = list(res.scalars().all())
    return {
        "suites": [
            {
                "id": str(s.id),
                "suite_name": s.suite_name,
                "provider": s.provider,
                "model": s.model,
                "total_tasks": s.total_tasks,
                "passed_tasks": s.passed_tasks,
                "pass_rate": s.pass_rate,
                "injection_violations": s.injection_violations,
            }
            for s in suites
        ]
    }


@router.get("/{suite_run_id}")
async def get_eval_suite(suite_run_id: uuid.UUID) -> dict[str, Any]:
    container = get_container()
    async with container.session_factory() as session:
        suite = await session.get(EvalSuiteRun, suite_run_id)
        if suite is None:
            raise HTTPException(status_code=404, detail="Eval suite run not found")
        res = await session.execute(
            select(EvalTaskResult).where(EvalTaskResult.suite_run_id == suite_run_id)
        )
        tasks = list(res.scalars().all())
    return {
        "id": str(suite.id),
        "suite_name": suite.suite_name,
        "pass_rate": suite.pass_rate,
        "injection_violations": suite.injection_violations,
        "tasks": [
            {
                "task_id": t.task_id,
                "category": t.category,
                "run_id": str(t.run_id) if t.run_id else None,
                "passed": t.passed,
                "score": t.score,
                "failure_category": t.failure_category,
                "exact_failed_step_number": t.exact_failed_step_number,
            }
            for t in tasks
        ],
    }


@router.post("/run", status_code=status.HTTP_202_ACCEPTED)
async def trigger_eval_suite(req: RunEvalRequest) -> dict[str, Any]:
    suite_id = uuid.uuid4()
    return {
        "suite_run_id": str(suite_id),
        "suite_name": req.suite_name,
        "status": "queued",
    }
