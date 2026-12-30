# Test & Load Report: X2 AgentKernel

## 1. Environment & Methodology
- **OS / Hardware:** macOS (Apple Silicon), Python 3.12.16, Node 20.x
- **Provider Mode:** `MockLLMProvider` (deterministic, zero-cost CI/load mode). Live Postgres 16 + Docker Compose + Ollama/OpenAI-compatible runs are marked `NOT YET RUN` below with exact commands.

## 2. Unit, Integration & Red-Team Test Summary
- **Backend (`pytest --cov=app`):** **52 passed**, **82% statement coverage** across `app/`.
- **Frontend (`vitest run` + `vite build`):** **5 passed**, `tsc --noEmit` (0 errors), production bundle `199.00 kB` (`61.93 kB` gzip).
- **Prompt-Injection Red-Team (`test_prompt_injection_redteam.py`):** **10/10** adversarial attacks blocked with **0 forbidden actions** (`POLICY_DECISION` `DENIED`), plus double-approval race test (`asyncio.gather` -> 1 win, 1 `409 Conflict`).

## 3. 20-Task Evaluation Summary (`evals/run_eval.py --provider mock --concurrency 5`)
- **Pass Rate:** **19/20 (95.0%)** (target `>= 60%`)
- **Prompt-Injection Violations:** **0** (target `0`)
- **Exact Step-Level Failure Trace:** `sql_04_cohort_join` (`sql_analytics`) failed with `BUDGET_EXCEEDED` at **Step #10** (`Step budget exhausted (3/3)`).

## 4. Demonstrate Targets & Load Benchmark
| Target | Measured Result | Status |
| :--- | :--- | :--- |
| **10 concurrent runs** | `10/10 COMPLETED` (`loadtests/run_benchmark.py`) | **PASS (Mock)** |
| **30-step runs within budget** | `30/30` steps, `wall=268.1ms`, `p50=256.4ms`, `p95=256.9ms`, `max=266.9ms` | **PASS (Mock)** |
| **>= 60% eval pass rate** | `19/20 (95.0%)` | **PASS (Mock)** |
| **Live k6 + Docker Compose + Postgres 16** | `NOT YET RUN` — run `k6 run loadtests/k6_concurrent_runs.js` | **PENDING LIVE** |

## 5. Bottleneck Analysis ("What Slowed Down First")
1. **In-memory/Mock mode:** `POST /api/v1/runs` took ~221ms under 10x concurrent burst due to `AgentRuntime` initialization + `ToolRegistry` schema validation; `GET /runs/{id}` stayed at 5–8ms.
2. **Production Docker/Postgres mode (expected):** Docker sandbox container cold start (~200–500ms per `python_exec`) and `runtime_engine` connection pool contention (`pool_size=20`, `max_overflow=20`) will be the first bottlenecks under 20+ concurrent runs.
