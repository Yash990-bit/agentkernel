# ADR-001: Step-by-Step (ReAct-Style) Agent Loop Architecture

- **Status:** Accepted
- **Date:** 2026-12-30

## Context

X2 requires an agent runtime built from scratch on raw model APIs capable of executing up to 30-step runs, enforcing strict step/token/wall-clock budgets, supporting human-in-the-loop approval for dangerous tools, and tracing every failure to an exact step. Two primary loop architectures exist:
1. **Step-by-step (ReAct-style) loop:** The model observes the current state, proposes one (or a small batch of) tool calls, receives the execution result, and repeats until completion or budget exhaustion.
2. **Plan-then-Execute loop:** The model generates a full multi-step DAG or sequential plan upfront, and an executor runs the plan before returning to the model.

## Decision

We will implement a **Step-by-step (ReAct-style) loop** with persisted state transitions after every single step.

## Alternatives

| Dimension | Step-by-Step (ReAct) | Plan-then-Execute |
| :--- | :--- | :--- |
| **Flexibility & Error Recovery** | High. Adapts immediately to SQL syntax errors, empty web results, or unexpected tool outputs. | Low. Upfront plans break when early steps return unexpected schemas or errors, requiring costly re-planning. |
| **Token Cost** | Moderate-to-high on long runs (context grows per step), mitigated by `tiktoken` windowing and `save_note`. | Lower upfront if plan succeeds on first try, but re-planning spikes token usage. |
| **Budget Enforcement** | Exact. Step, token, and wall-clock budgets are checked before every model call and tool execution. | Harder to bound mid-plan without aborting partially completed side effects. |
| **Step-Level Debugging** | Superior. Every `(thought, tool_call, observation, tokens, latency)` tuple maps 1:1 to a DB row and UI trace node. | Harder to attribute a downstream failure to a flawed upfront planning assumption vs. execution. |

## Consequences

- **Positive:** Clean 1:1 mapping between loop iterations and `run_steps` database records; trivial to pause/resume for human approval; natural recovery from tool errors.
- **Negative:** Long 30-step runs accumulate context tokens, requiring disciplined context windowing and scratchpad notes (`save_note` / `read_notes`).

## Implementation Notes

- Each iteration executes: `check_budgets() -> build_context() -> call_provider() -> validate_tool_calls() -> evaluate_policy() -> execute_or_pause() -> persist_step()`.
- Budget exhaustion (`max_steps`, `max_tokens`, `max_wall_seconds`) terminates the loop deterministically with status `budget_exceeded`.
