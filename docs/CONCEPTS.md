# Core Concepts & Engineering Lessons

## 1. ReAct-Style Step Loop vs. Plan-then-Execute
X2 uses an explicit step-by-step ReAct loop (`AgentRuntime`) where every iteration checks budgets, calls the raw LLM API, validates tool calls, evaluates `PolicyEngine`, executes tools, and persists a `RunStep` row. This gives exact step-level debugging (`failed_step_id`) and immediate recovery from tool/SQL errors.

## 2. Raw Tool Calling & JSON Schema Validation
All tools register a `Draft202012Validator`-checked JSON Schema with `additionalProperties: false`. Malformed LLM JSON or schema mismatches are returned as structured `TOOL_RESULT` errors so the model can self-correct without crashing the runtime.

## 3. MCP JSON-RPC 2.0 Lifecycle
`MCPClient` implements `initialize` -> `notifications/initialized` -> `tools/list` (cursor-paginated) -> `tools/call` directly over `StdioMCPTransport` (scrubbed env, continuous `stderr` drain) and `HttpMCPTransport` (SSRF-validated, DNS-pinned).

## 4. Budgets & Loop Detection
`BudgetTracker` uses `time.monotonic()` to enforce `max_steps`, `max_total_tokens`, `max_wall_time_sec`, and `max_consecutive_tool_errors` before every LLM and tool call. `LoopDetector` hashes `(tool_name, canonical_args)` to warn on repeat #2 and halt on repeat #3.

## 5. Context Compaction & Saved Notes
`ContextManager` groups `(assistant tool_calls, tool results)` into atomic turns so tool pairs are never orphaned, then applies 3-level progressive compaction (output shrinking, deterministic history folding, hard drop guard) while pinning system policy, `[SAVED_NOTES]`, and user goal.

## 6. Defense-in-Depth: SQL, File, SSRF & Docker Sandbox
- **SQL:** `sqlglot` AST validation + `SET TRANSACTION READ ONLY` + `agent_ro` SELECT-only role.
- **File:** `0700` per-run workspace, `Path.resolve().is_relative_to()`, atomic `mkstemp` + `os.replace`, blocked `.env`/`id_rsa`/`.git`.
- **Web:** `validate_url_ssrf` blocks private/loopback/CGNAT/IPv4-mapped IPv6, pins DNS, sets `trust_env=False`, and wraps output in `<<<UNTRUSTED_WEB_CONTENT>>>`.
- **Python:** Ephemeral Docker container (`--network none --read-only --cap-drop ALL --user 10001:10001`).

## 7. Indirect Prompt Injection & Taint Tracking
Untrusted tool outputs set `run.taint_state = True`. `PolicyEngine` deterministically **DENIES** `HIGH`-risk tools and **ESCALATES** `MEDIUM`-risk tools to `ApprovalService` when tainted—even if the LLM is completely fooled.
