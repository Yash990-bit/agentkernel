# ADR-004: Python Sandbox Isolation

- **Status:** Accepted
- **Date:** 2026-12-30

## Context

X2 provides a Python execution tool so the agent can perform data analysis, calculations, and transformations. Executing LLM-generated Python code via bare `exec()` or `subprocess.run()` on the host exposes the runtime, environment variables (`.env`, DB credentials), and filesystem to arbitrary code execution.

## Decision

Python tool execution will run inside **ephemeral, locked-down Docker containers** (`python:3.12-slim`) by default.

### Threat Model & Mitigations
- **Network Exfiltration:** `--network=none` disables all network interfaces.
- **Filesystem Tampering:** `--read-only` root filesystem with a small, size-limited `/tmp` tmpfs.
- **Privilege Escalation:** `--cap-drop=ALL`, `--security-opt=no-new-privileges`, non-root user.
- **Resource Exhaustion (Fork Bombs / OOM):** `--memory=256m`, `--cpus=0.5`, `--pids-limit=64`, and a strict wall-clock timeout (default 10s) with container `kill` on expiry.

## Alternatives

1. **Bare `exec()` / `RestrictedPython`:** Easily bypassed via Python object introspection (`__subclasses__`, etc.).
2. **Firecracker / gVisor:** Stronger isolation, but adds heavy operational complexity for a local/Docker Compose project.

## Consequences

- **Positive:** Strong process, network, and filesystem isolation; clean cleanup (`--rm`) after every execution.
- **Negative:** Requires Docker daemon access from the backend container (or host) and adds ~200–500ms container startup overhead per call.

## Implementation Notes

- `SANDBOX_MODE=docker` is the default.
- A `local` fallback mode (`SANDBOX_MODE=local`) may be enabled explicitly for environments without Docker-in-Docker, clearly logged as a reduced-isolation dev mode.
