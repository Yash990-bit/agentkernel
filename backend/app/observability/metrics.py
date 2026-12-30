from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

RUNS_TOTAL = Counter("x2_runtime_runs_total", "Total agent runs", ["status", "provider"])
ACTIVE_RUNS = Gauge("x2_active_runs", "Currently active agent runs")
RUN_DURATION_SECONDS = Histogram("x2_runtime_run_duration_seconds", "Agent run duration in seconds")
RUN_STEPS_TOTAL = Counter("x2_run_steps_total", "Total steps executed across runs")
TOKENS_TOTAL = Counter("x2_tokens_total", "Total LLM tokens consumed", ["type", "provider"])
TOOL_DURATION_SECONDS = Histogram(
    "x2_tool_duration_seconds", "Tool execution duration in seconds", ["tool", "status"]
)
POLICY_DECISIONS_TOTAL = Counter(
    "x2_policy_decisions_total", "Policy engine decisions", ["decision", "rule_id"]
)
BUDGET_EXCEEDED_TOTAL = Counter(
    "x2_budget_exceeded_total", "Budget exhaustion events", ["reason"]
)
CONTEXT_COMPACTIONS_TOTAL = Counter(
    "x2_runtime_context_compactions_total", "Total context compactions"
)
APPROVALS_PENDING = Gauge("x2_approvals_pending", "Currently pending human approvals")
