# X2: Agent Runtime from Scratch (AgentKernel)

A production-grade AI agent runtime built **from scratch** on raw model APIs—without LangChain, LangGraph, CrewAI, AutoGen, PydanticAI, LlamaIndex Agents, or OpenAI Agents SDK.

## Key Features
- **Raw Step-by-Step Agent Loop:** Built directly on `httpx` + Pydantic v2 + PostgreSQL 16.
- **Deterministic Security:** Provenance/taint tracking, `sqlglot` AST SQL validation, SSRF-safe web fetch, ephemeral Docker Python sandbox, and human-in-the-loop approval gates.
- **Custom MCP Client:** Raw JSON-RPC client connecting to `mcp_demo_server`.
- **Full Observability & Trace Viewer:** OpenTelemetry, Prometheus, Grafana, Loki, and a React + TypeScript + Tailwind trace UI.
- **Evaluation & Load Testing:** 20-task evaluation suite and k6 concurrency tests.

## Quick Start

```bash
# 1. Copy environment template
cp .env.example .env

# 2. Install backend dependencies
make setup

# 3. Run lint, typecheck, and unit tests
make lint
make typecheck
make test
```

## Documentation
- [Product Requirements Document (PRD)](docs/PRD.md)
- [Architecture & Trust Boundaries](docs/ARCHITECTURE.md)
- [Architecture Decision Records (ADRs)](docs/adr/)
- [Concepts & Lessons](docs/CONCEPTS.md)
- [Error Log](docs/ERRORS.md)

## Commit Convention
We follow Conventional Commits:
- `feat:` new feature
- `fix:` bug fix
- `docs:` documentation only
- `chore:` scaffolding, tooling, dependencies
- `test:` tests and evals
- `refactor:` code restructuring without behavior change
