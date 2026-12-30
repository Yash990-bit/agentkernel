from __future__ import annotations

from app.db.models import RunStatus

_LEGAL_TRANSITIONS: dict[RunStatus, set[RunStatus]] = {
    RunStatus.PENDING: {RunStatus.RUNNING, RunStatus.CANCELLED, RunStatus.FAILED},
    RunStatus.RUNNING: {
        RunStatus.AWAITING_APPROVAL,
        RunStatus.COMPLETED,
        RunStatus.FAILED,
        RunStatus.BUDGET_EXCEEDED,
        RunStatus.CANCELLED,
        RunStatus.TIMED_OUT,
    },
    RunStatus.AWAITING_APPROVAL: {
        RunStatus.RUNNING,
        RunStatus.CANCELLED,
        RunStatus.TIMED_OUT,
        RunStatus.FAILED,
    },
    RunStatus.COMPLETED: set(),
    RunStatus.FAILED: set(),
    RunStatus.BUDGET_EXCEEDED: set(),
    RunStatus.CANCELLED: set(),
    RunStatus.TIMED_OUT: set(),
}


class InvalidStateTransitionError(ValueError):
    """Raised on an illegal RunStatus transition."""


def validate_transition(old_status: RunStatus, new_status: RunStatus) -> None:
    """Ensure a RunStatus transition is explicitly permitted."""
    if old_status == new_status:
        return
    allowed = _LEGAL_TRANSITIONS.get(old_status, set())
    if new_status not in allowed:
        raise InvalidStateTransitionError(
            f"Illegal run state transition: {old_status.value} -> {new_status.value}"
        )
