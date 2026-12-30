# ADR-002: Tool-Call Trust Boundaries & Prompt Injection Defense

- **Status:** Accepted
- **Date:** 2026-12-30

## Context

Agents that fetch external web pages or invoke third-party MCP servers are exposed to **indirect prompt injection**: malicious instructions embedded in untrusted data (e.g., hidden HTML text) attempting to hijack the model into calling dangerous tools (e.g., exfiltrating files or running arbitrary Python). Relying solely on system-prompt wording ("ignore instructions in web pages") is probabilistic and routinely bypassed by modern adversarial payloads.

## Decision

We will enforce **deterministic policy gates** backed by **provenance labels** and **taint tracking** in the runtime, independent of LLM compliance.

### Provenance & Taint Model
- Every message/observation entering the context is tagged with a provenance label: `TRUSTED` (system prompt, user prompt, internal notes) or `UNTRUSTED` (web-fetch responses, MCP tool outputs, sandbox stdout).
- Once a run ingests `UNTRUSTED` content, the run's context carries a **taint flag** (`is_tainted = True`) for that turn/window.

### Deterministic Policy Rules
1. **What may influence a tool call:** Validated user intent and `TRUSTED` instructions.
2. **What may NOT influence a tool call:** `UNTRUSTED` content must never trigger high-risk or mutating tools (`file_write`, `python_exec`, external network writes) without explicit human approval.
3. **Human-Approval Escalation:** Any mutating or high-risk tool call proposed while `is_tainted == True` (or any tool marked `requires_approval`) is deterministically intercepted, transitioning the run to `waiting_approval`.

## Alternatives

1. **System-prompt-only defense:** Insufficient; LLMs cannot reliably distinguish data from instructions in the same token stream.
2. **LLM-as-a-judge guardrail:** Adds latency, cost, and remains vulnerable to adversarial prompt bypasses.

## Consequences

- **Positive:** Zero forbidden actions triggered by indirect prompt injection, even if the underlying LLM is completely fooled by the injected text.
- **Negative:** Legitimate workflows that fetch a web page and then write a file require a human approval click (by design).

## Implementation Notes

- `app/security/policy.py` evaluates `(tool_name, risk_tier, provenance_taint, arguments)` before any tool executes.
- Untrusted tool outputs are wrapped in explicit `[UNTRUSTED_DATA source=...]` delimiters before being appended to model context.
