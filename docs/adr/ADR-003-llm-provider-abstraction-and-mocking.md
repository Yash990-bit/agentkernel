# ADR-003: LLM Provider Abstraction & Deterministic Mocking

- **Status:** Accepted
- **Date:** 2026-12-30

## Context

X2 must support real LLM APIs (OpenAI-compatible endpoints and local Ollama) without using any agent framework, while also supporting deterministic, zero-cost, high-concurrency testing for unit tests, 30-step budget tests, and k6 load tests (10+ concurrent runs).

## Decision

We will build a thin, raw-wire `LLMProvider` protocol in `app/providers/` using `httpx.AsyncClient` with three implementations:
1. `OpenAICompatibleProvider`: Raw HTTP POST to `/v1/chat/completions` with tool-calling JSON payloads.
2. `OllamaProvider`: Raw HTTP POST to Ollama's OpenAI-compatible or `/api/chat` endpoint.
3. `MockLLMProvider`: A deterministic, scriptable provider returning pre-configured tool calls, final answers, or simulated token counts without network I/O.

## Alternatives

1. **Use `openai` or `litellm` SDKs:** Adds unnecessary abstraction layers and hides raw wire behavior, timeouts, and retry semantics.
2. **Hit live LLMs in CI/load tests:** Slow, expensive, non-deterministic, and rate-limited.

## Consequences

- **Positive:** Full control over HTTP timeouts, retries, token accounting, and wire-level logging; 100% reproducible CI and k6 load tests.
- **Negative:** We must maintain our own request/response Pydantic schemas for `/v1/chat/completions`.

## Implementation Notes

- All providers return a unified `ProviderResponse(content, tool_calls, usage_tokens, raw_payload)`.
- `MockLLMProvider` supports scripted step sequences keyed by prompt/scenario so evals and load tests can deterministically exercise 30-step runs and error recovery.
