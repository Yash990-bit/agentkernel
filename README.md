# X2: AgentKernel — Agent Runtime from Scratch

A production-grade AI agent runtime built **from scratch** on raw model APIs—without LangChain, LangGraph, CrewAI, AutoGen, PydanticAI, LlamaIndex Agents, or OpenAI Agents SDK.

## Architecture
```mermaid
flowchart LR
    UI["React Trace Viewer"] --> API["FastAPI Control Plane"]
    API --> Loop["ReAct Agent Loop + Budgets"]
    Loop --> Policy["Deterministic Policy & Taint Engine"]
    Loop --> Ctx["Context Manager (tiktoken)"]
    Loop --> Reg["JSON-Schema Tool Registry"]
    Reg --> Tools["SQL (sqlglot) / File / Web (SSRF) / Docker Python / MCP"]
```

## Zero-API-Key Quickstart (`MockLLMProvider`)
```bash
# 1. Backend
cd backend && uv venv --python 3.12 .venv && .venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m pytest -v

# 2. Run 20-task evaluation suite (mock)
cd .. && backend/.venv/bin/python -m evals.run_eval --provider mock --concurrency 5

# 3. Run 10-concurrent 30-step benchmark
backend/.venv/bin/python loadtests/run_benchmark.py

# 4. Frontend Trace Viewer
cd frontend && npm install && npm run dev
```

## Ollama & OpenAI-Compatible Setup
Set `LLM_PROVIDER=ollama` (or `openai_compat`), `LLM_BASE_URL`, `LLM_MODEL`, and `LLM_API_KEY` in `.env` (see [.env.example](file:///Users/yashraghubanshi/Desktop/agentkernel/.env.example)).

## Production Docker Compose
```bash
docker compose -f infra/docker/docker-compose.yml --profile observability up -d
```

## Documentation
- [PRD](docs/PRD.md) | [Architecture](docs/ARCHITECTURE.md) | [Database](docs/DATABASE.md) | [API](docs/API.md)
- [Test & Load Report](docs/TEST_AND_LOAD_REPORT.md) | [Concepts](docs/CONCEPTS.md) | [Errors](docs/ERRORS.md)
- [ADRs](docs/adr/)
