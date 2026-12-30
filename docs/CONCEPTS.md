# Core Concepts & Engineering Lessons

> This document is updated progressively as we build and test X2. Each section captures real architectural trade-offs and lessons learned from implementation.

## 1. Raw Agent Loops vs. Frameworks
*(To be populated during Step 2–3: state transitions, step persistence, and why explicit loops beat magic abstractions.)*

## 2. Tool Registry, JSON Schema & Validation
*(To be populated during Step 4: schema validation failures, structured error feedback to the model.)*

## 3. Trust Boundaries, Provenance & Indirect Prompt Injection
*(To be populated during Step 5–6: taint tracking, deterministic policy gates, and why system prompts alone fail.)*

## 4. Context Windowing & Scratchpad Notes
*(To be populated during Step 7: `tiktoken` budgeting, pruning strategies, and `save_note` patterns.)*

## 5. Sandboxing & Read-Only Data Isolation
*(To be populated during Step 8: Docker container hardening, `sqlglot` AST validation, SSRF protection.)*

## 6. Custom MCP Client Implementation
*(To be populated during Step 9: JSON-RPC over stdio/HTTP, dynamic tool discovery, untrusted output tagging.)*

## 7. Observability, Evals & Load Testing
*(To be populated during Step 10–12: OTel spans, 20-task eval failure analysis, 10-concurrent-run k6 tuning.)*
