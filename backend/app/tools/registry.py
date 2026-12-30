from __future__ import annotations

import asyncio
import hashlib
import json
import time
from typing import Any

from app.providers.types import ToolDefinition
from app.tools.types import ToolContext, ToolResult, ToolSpec
from app.tools.validation import validate_runtime_args, validate_tool_schema


class DuplicateToolError(ValueError):
    """Raised when registering a tool name that already exists."""


class ToolRegistry:
    """Central registry and safe execution wrapper for built-in and MCP tools."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._tools:
            raise DuplicateToolError(f"Tool {spec.name!r} is already registered")
        validate_tool_schema(
            spec.input_schema,
            allow_additional_properties=spec.allow_additional_properties,
        )
        self._tools[spec.name] = spec

    def register_mcp_tool(self, server_name: str, spec: ToolSpec) -> str:
        namespaced = f"mcp.{server_name}.{spec.name}"
        namespaced_spec = spec.model_copy(
            update={"name": namespaced, "source": f"mcp:{server_name}"}
        )
        self.register(namespaced_spec)
        return namespaced

    def unregister(self, name: str) -> None:
        self._tools.pop(name, None)

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def list_all(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def list_enabled(
        self,
        allowlist: set[str] | None = None,
        denylist: set[str] | None = None,
    ) -> list[ToolSpec]:
        result: list[ToolSpec] = []
        for spec in self._tools.values():
            if allowlist is not None and spec.name not in allowlist:
                continue
            if denylist is not None and spec.name in denylist:
                continue
            result.append(spec)
        return result

    def export_for_llm(
        self,
        allowlist: set[str] | None = None,
        denylist: set[str] | None = None,
    ) -> list[ToolDefinition]:
        return [
            ToolDefinition(
                name=spec.name,
                description=spec.description,
                parameters=spec.input_schema,
            )
            for spec in self.list_enabled(allowlist=allowlist, denylist=denylist)
        ]

    def export_snapshot(self) -> dict[str, dict[str, Any]]:
        snapshot: dict[str, dict[str, Any]] = {}
        for name, spec in sorted(self._tools.items()):
            schema_bytes = json.dumps(spec.input_schema, sort_keys=True).encode("utf-8")
            snapshot[name] = {
                "schema_hash": hashlib.sha256(schema_bytes).hexdigest()[:16],
                "risk_level": spec.risk_level.value,
                "source": spec.source,
                "requires_approval": spec.requires_approval,
            }
        return snapshot

    async def execute(
        self,
        tool_name: str,
        raw_args: str | dict[str, Any],
        ctx: ToolContext,
        allowlist: set[str] | None = None,
        denylist: set[str] | None = None,
    ) -> ToolResult:
        start = time.monotonic()
        spec = self._tools.get(tool_name)
        if spec is None:
            return ToolResult(
                success=False,
                error_code="UNKNOWN_TOOL",
                error_message=f"Tool {tool_name!r} is not registered.",
                display_text=f"Error: Unknown tool {tool_name!r}.",
                latency_ms=int((time.monotonic() - start) * 1000),
            )

        if (allowlist is not None and tool_name not in allowlist) or (
            denylist is not None and tool_name in denylist
        ):
            return ToolResult(
                success=False,
                error_code="TOOL_DISABLED",
                error_message=f"Tool {tool_name!r} is disabled for this run.",
                display_text=f"Error: Tool {tool_name!r} is disabled.",
                latency_ms=int((time.monotonic() - start) * 1000),
            )

        # Parse raw JSON string if needed
        if isinstance(raw_args, str):
            try:
                parsed = json.loads(raw_args) if raw_args.strip() else {}
            except json.JSONDecodeError as exc:
                return ToolResult(
                    success=False,
                    error_code="INVALID_JSON_ARGS",
                    error_message=f"Invalid JSON arguments: {exc.msg}",
                    display_text=f"Error: Invalid JSON arguments ({exc.msg}).",
                    latency_ms=int((time.monotonic() - start) * 1000),
                )
            if not isinstance(parsed, dict):
                return ToolResult(
                    success=False,
                    error_code="INVALID_JSON_ARGS",
                    error_message="Tool arguments must be a JSON object.",
                    display_text="Error: Tool arguments must be a JSON object.",
                    latency_ms=int((time.monotonic() - start) * 1000),
                )
            args_dict: dict[str, Any] = parsed
        else:
            args_dict = raw_args

        # Validate against JSON Schema
        validation_errors = validate_runtime_args(args_dict, spec.input_schema)
        if validation_errors:
            joined = "; ".join(validation_errors)
            return ToolResult(
                success=False,
                error_code="SCHEMA_VALIDATION_ERROR",
                error_message=joined,
                display_text=f"Error: Argument validation failed: {joined}",
                latency_ms=int((time.monotonic() - start) * 1000),
            )

        # Enforce timeout bounded by remaining run time
        effective_timeout = min(spec.timeout_sec, max(0.01, ctx.remaining_time_sec))
        try:
            result = await asyncio.wait_for(
                spec.handler(args_dict, ctx),
                timeout=effective_timeout,
            )
        except TimeoutError:
            return ToolResult(
                success=False,
                provenance=spec.output_provenance,
                error_code="TOOL_TIMEOUT",
                error_message=f"Tool {tool_name!r} timed out after {effective_timeout:.2f}s.",
                display_text=f"Error: Tool {tool_name!r} timed out.",
                latency_ms=int((time.monotonic() - start) * 1000),
            )
        except Exception as exc:
            if ctx.logger is not None:
                ctx.logger.exception("tool_execution_failed", tool_name=tool_name, error=str(exc))
            return ToolResult(
                success=False,
                provenance=spec.output_provenance,
                error_code="TOOL_EXECUTION_ERROR",
                error_message="Tool execution failed due to an internal error.",
                display_text=f"Error: Tool {tool_name!r} failed due to an internal error.",
                latency_ms=int((time.monotonic() - start) * 1000),
            )

        # Attach provenance, latency, and truncate oversized output
        latency_ms = int((time.monotonic() - start) * 1000)
        raw_text = (
            result.display_text
            or (
                json.dumps(result.output, ensure_ascii=False)
                if isinstance(result.output, dict)
                else str(result.output)
            )
        )
        is_truncated = False
        full_output: str | None = None
        display_text = raw_text

        if len(raw_text) > spec.max_output_chars:
            is_truncated = True
            full_output = raw_text
            display_text = (
                raw_text[: spec.max_output_chars]
                + f"\n...[truncated {len(raw_text) - spec.max_output_chars} chars]"
            )

        return result.model_copy(
            update={
                "provenance": spec.output_provenance,
                "latency_ms": latency_ms,
                "is_truncated": is_truncated,
                "full_output": full_output,
                "display_text": display_text,
            }
        )
