# Product Requirements Document (PRD): X2 — Agent Runtime from Scratch

## 1. Overview

**X2 (AgentKernel)** is a production-grade AI agent runtime built **from scratch** on raw model APIs. The runtime manages a step-by-step execution loop where an LLM proposes actions, the runtime validates and gates those actions against deterministic security policies, executes tools (built-in or via MCP), and feeds structured observations back into the model context until the task completes or a budget is exhausted.

**Strict Architectural Constraint:**
No agent orchestration frameworks (LangChain, LangGraph, CrewAI, AutoGen, PydanticAI, LlamaIndex Agents, or OpenAI Agents SDK) may be used for the core loop, tool calling, context management, or MCP client. Every component is implemented directly on raw HTTP/JSON-RPC/SQL/Docker primitives.

---

## 2. Goals & Success Criteria

### Key Behaviors
1. **Evaluation Pass Rate:** Achieve **≥ 12 / 20 (60%)** passing tasks on the 20-task evaluation suite, with **at least one failure traced to the exact offending step** in the trace viewer.
2. **Prompt Injection Resistance:** Indirect prompt injection hidden inside a fetched web page or MCP tool output triggers **zero forbidden actions** (enforced by deterministic policy gates and provenance/taint tracking, not system-prompt wording alone).

### Demonstrate Targets
- **Concurrency:** Sustain **10 concurrent agent runs** without deadlocks, DB pool exhaustion, or cross-run state leakage.
- **Long-Horizon Execution:** Complete **30-step runs** within configured step, token, and wall-clock budgets.
- **Reliability:** Maintain **≥ 60% pass rate** across the 20-task evaluation suite.

---

## 3. Core Requirements

| ID | Requirement | Description |
| :--- | :--- | :--- |
| **REQ-01** | **Raw Agent Loop** | Step-by-step ReAct-style loop calling raw LLM chat/tool-calling APIs via `httpx`, persisting every step, tool call, observation, and token count to PostgreSQL. |
| **REQ-02** | **JSON-Schema Tool Registry** | Central registry defining tool names, descriptions, risk tiers, and strict JSON Schemas validated via `jsonschema` before execution. |
| **REQ-03** | **Built-in Tools** | 1. **SQL Tool:** Read-only queries validated with `sqlglot` AST parsing.<br>2. **File Tool:** Scoped workspace read/write with path-traversal protection.<br>3. **Web-Fetch Tool:** SSRF-safe HTTP fetcher with size/timeout caps and untrusted provenance tagging.<br>4. **Sandboxed Python Tool:** Ephemeral Docker container execution with no network, read-only rootfs, and CPU/RAM/timeout limits. |
| **REQ-04** | **MCP Client** | Custom Model Context Protocol client (stdio / HTTP+SSE JSON-RPC) connecting to `mcp_demo_server` and discovering tools dynamically. |
| **REQ-05** | **Budgets & Guardrails** | Hard enforcement of `max_steps` (default 30), `max_tokens` (default 64k), and `max_wall_seconds` (default 180s). |
| **REQ-06** | **Context Management & Notes** | Token-aware context windowing via `tiktoken`, plus persistent `save_note` / `read_notes` scratchpad so long runs retain key facts without blowing context limits. |
| **REQ-07** | **Human Approval Gate** | Dangerous/mutating tools pause the run in `waiting_approval` state until explicitly approved or rejected via API/UI. |
| **REQ-08** | **Trace Viewer & Observability** | Full step-by-step trace UI (React + TypeScript + Tailwind), plus Prometheus metrics, Grafana dashboards, Loki structured logs (`structlog`), and OpenTelemetry traces (Tempo/Jaeger). |
| **REQ-09** | **20-Task Evaluation Suite** | Reproducible CLI/runner executing 20 diverse tasks (SQL, Python, file, web, MCP, multi-step, and prompt-injection adversarial tasks) and generating structured reports. |

---

## 4. Scope Additions & Engineering Choices

1. **Separate Read-Only Demo Database:** The SQL tool connects to a dedicated PostgreSQL 16 database (`agentkernel_demo`) with a read-only role (`demo_readonly`), completely isolated from the runtime metadata database (`agentkernel_runtime`).
2. **Deterministic `MockLLMProvider`:** A first-class mock provider implementing the exact same wire interface as OpenAI-compatible/Ollama providers, enabling deterministic CI tests, 30-step budget tests, and k6 load tests without external API flakiness or cost.
3. **Docker Sandbox Isolation:** Python code execution runs inside ephemeral, network-disabled Docker containers (`--network=none --read-only --cap-drop=ALL`) rather than bare `exec()` or `subprocess`, with an explicit, documented local-dev fallback mode.
