from __future__ import annotations

import enum
import time

from pydantic import BaseModel


class BudgetExceededReason(enum.StrEnum):
    STEP_LIMIT = "STEP_LIMIT"
    TOKEN_LIMIT = "TOKEN_LIMIT"
    TIME_LIMIT = "TIME_LIMIT"
    REPEATED_ERROR_LIMIT = "REPEATED_ERROR_LIMIT"
    LOOP_DETECTED = "LOOP_DETECTED"


class RunBudget(BaseModel):
    """Configurable resource limits for a single agent run."""

    max_steps: int = 30
    max_total_tokens: int = 60000
    max_wall_time_sec: float = 180.0
    max_consecutive_tool_errors: int = 5
    max_identical_calls: int = 3


class BudgetExceededError(Exception):
    """Raised when a run exceeds any configured budget."""

    def __init__(self, reason: BudgetExceededReason, message: str) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message


class BudgetTracker:
    """Tracks steps, tokens, consecutive errors, and monotonic wall time."""

    def __init__(self, budget: RunBudget) -> None:
        self.budget = budget
        self.steps_used: int = 0
        self.prompt_tokens: int = 0
        self.completion_tokens: int = 0
        self.total_tokens: int = 0
        self.consecutive_tool_errors: int = 0
        self._start_monotonic: float = time.monotonic()

    @property
    def remaining_wall_time_sec(self) -> float:
        elapsed = time.monotonic() - self._start_monotonic
        return max(0.0, self.budget.max_wall_time_sec - elapsed)

    def check_can_proceed(self) -> None:
        """Verify all budgets before an LLM call or tool execution."""
        if self.steps_used >= self.budget.max_steps:
            raise BudgetExceededError(
                BudgetExceededReason.STEP_LIMIT,
                f"Step budget exhausted ({self.steps_used}/{self.budget.max_steps})",
            )
        if self.total_tokens >= self.budget.max_total_tokens:
            raise BudgetExceededError(
                BudgetExceededReason.TOKEN_LIMIT,
                f"Token budget exhausted ({self.total_tokens}/{self.budget.max_total_tokens})",
            )
        if self.remaining_wall_time_sec <= 0.0:
            raise BudgetExceededError(
                BudgetExceededReason.TIME_LIMIT,
                f"Wall-time budget exhausted ({self.budget.max_wall_time_sec}s)",
            )
        if self.consecutive_tool_errors >= self.budget.max_consecutive_tool_errors:
            raise BudgetExceededError(
                BudgetExceededReason.REPEATED_ERROR_LIMIT,
                f"Consecutive tool error limit reached ({self.consecutive_tool_errors})",
            )

    def record_llm_usage(self, prompt_tokens: int, completion_tokens: int) -> None:
        self.prompt_tokens += prompt_tokens
        self.completion_tokens += completion_tokens
        self.total_tokens += prompt_tokens + completion_tokens

    def record_step(self) -> None:
        self.steps_used += 1

    def record_tool_outcome(self, success: bool) -> None:
        if success:
            self.consecutive_tool_errors = 0
        else:
            self.consecutive_tool_errors += 1
