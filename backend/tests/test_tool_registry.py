from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest

from app.db.models import Provenance
from app.tools.registry import DuplicateToolError, ToolRegistry
from app.tools.types import RiskLevel, ToolContext, ToolResult, ToolSpec
from app.tools.validation import MAX_ARGS_BYTES, SchemaRegistrationError


def _make_ctx(remaining: float = 30.0) -> ToolContext:
    return ToolContext(
        run_id="run-123",
        workspace_dir=Path("/tmp"),
        remaining_time_sec=remaining,
    )


async def _echo_handler(args: dict[str, Any], _ctx: ToolContext) -> ToolResult:
    return ToolResult(success=True, output={"echo": args["text"]}, display_text=args["text"])


def _echo_spec(
    name: str = "echo",
    timeout_sec: float = 5.0,
    max_output_chars: int = 100,
) -> ToolSpec:
    return ToolSpec(
        name=name,
        description="Echo input text",
        input_schema={
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
            "additionalProperties": False,
        },
        risk_level=RiskLevel.LOW,
        timeout_sec=timeout_sec,
        max_output_chars=max_output_chars,
        output_provenance=Provenance.TRUSTED_SYSTEM,
        handler=_echo_handler,
    )


def test_registration_duplicate_and_invalid_schema() -> None:
    reg = ToolRegistry()
    reg.register(_echo_spec())

    with pytest.raises(DuplicateToolError):
        reg.register(_echo_spec())

    # Missing additionalProperties: false
    with pytest.raises(SchemaRegistrationError):
        reg.register(
            ToolSpec(
                name="bad_policy",
                description="Missing additionalProperties",
                input_schema={"type": "object", "properties": {"a": {"type": "string"}}},
                handler=_echo_handler,
            )
        )

    # Invalid JSON schema
    with pytest.raises(SchemaRegistrationError):
        reg.register(
            ToolSpec(
                name="invalid_schema",
                description="Bad schema",
                input_schema={"type": "not_a_real_type"},
                handler=_echo_handler,
            )
        )


def test_mcp_namespacing_and_exports() -> None:
    reg = ToolRegistry()
    reg.register(_echo_spec())
    namespaced = reg.register_mcp_tool("weather", _echo_spec(name="get_forecast"))
    assert namespaced == "mcp.weather.get_forecast"

    llm_tools = reg.export_for_llm(denylist={"echo"})
    assert [t.name for t in llm_tools] == ["mcp.weather.get_forecast"]

    snapshot = reg.export_snapshot()
    assert "echo" in snapshot
    assert snapshot["mcp.weather.get_forecast"]["source"] == "mcp:weather"


async def test_validation_errors_and_oversized_payload() -> None:
    reg = ToolRegistry()
    reg.register(_echo_spec())
    ctx = _make_ctx()

    # Unknown tool
    r_unk = await reg.execute("missing", "{}", ctx)
    assert not r_unk.success and r_unk.error_code == "UNKNOWN_TOOL"

    # Invalid JSON
    r_json = await reg.execute("echo", "{bad", ctx)
    assert not r_json.success and r_json.error_code == "INVALID_JSON_ARGS"

    # Additional property rejected
    r_extra = await reg.execute("echo", {"text": "hi", "extra": 1}, ctx)
    assert not r_extra.success and r_extra.error_code == "SCHEMA_VALIDATION_ERROR"

    # Wrong type
    r_type = await reg.execute("echo", {"text": 123}, ctx)
    assert not r_type.success and r_type.error_code == "SCHEMA_VALIDATION_ERROR"

    # Missing required
    r_req = await reg.execute("echo", {}, ctx)
    assert not r_req.success and r_req.error_code == "SCHEMA_VALIDATION_ERROR"

    # Oversized payload (> 64 KB)
    r_big = await reg.execute("echo", {"text": "a" * (MAX_ARGS_BYTES + 100)}, ctx)
    assert not r_big.success and r_big.error_code == "SCHEMA_VALIDATION_ERROR"


async def test_timeout_truncation_and_exception_containment() -> None:
    reg = ToolRegistry()

    async def slow_handler(_args: dict[str, Any], _ctx: ToolContext) -> ToolResult:
        await asyncio.sleep(1.0)
        return ToolResult(success=True, output="done")

    async def crash_handler(_args: dict[str, Any], _ctx: ToolContext) -> ToolResult:
        raise RuntimeError("DB_PASSWORD=super_secret_123")

    reg.register(_echo_spec(name="slow", timeout_sec=0.05).model_copy(update={"handler": slow_handler}))
    reg.register(_echo_spec(name="crash").model_copy(update={"handler": crash_handler}))
    reg.register(_echo_spec(name="long_out", max_output_chars=20))

    ctx = _make_ctx()

    r_to = await reg.execute("slow", {"text": "x"}, ctx)
    assert not r_to.success and r_to.error_code == "TOOL_TIMEOUT"

    r_err = await reg.execute("crash", {"text": "x"}, ctx)
    assert not r_err.success and r_err.error_code == "TOOL_EXECUTION_ERROR"
    assert "super_secret_123" not in (r_err.error_message or "")
    assert "super_secret_123" not in r_err.display_text

    r_trunc = await reg.execute("long_out", {"text": "a" * 50}, ctx)
    assert r_trunc.success
    assert r_trunc.is_truncated is True
    assert r_trunc.full_output == "a" * 50
    assert len(r_trunc.display_text) < 50 + 40
