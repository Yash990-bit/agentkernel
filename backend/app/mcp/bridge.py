from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import BaseModel, Field

from app.db.models import Provenance
from app.mcp.client import MCPClient
from app.tools.registry import ToolRegistry
from app.tools.types import RiskLevel, ToolContext, ToolResult, ToolSpec
from app.tools.validation import SchemaRegistrationError, validate_tool_schema


class MCPToolPolicyOverride(BaseModel):
    risk_level: RiskLevel = RiskLevel.HIGH
    requires_approval: bool = True


class MCPServerPolicy(BaseModel):
    """Trusted server policy overrides; defaults to HIGH risk + approval required."""

    tool_overrides: dict[str, MCPToolPolicyOverride] = Field(default_factory=dict)


def _format_mcp_content(content_blocks: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for block in content_blocks:
        btype = block.get("type", "text")
        if btype == "text":
            parts.append(str(block.get("text", "")))
        elif btype == "json":
            parts.append(json.dumps(block.get("data", {}), ensure_ascii=False))
        else:
            parts.append(f"[Unsupported MCP content block: {btype}]")
    return "\n".join(parts)


async def register_mcp_server_tools(
    registry: ToolRegistry,
    client: MCPClient,
    server_name: str,
    policy: MCPServerPolicy | None = None,
) -> list[str]:
    """Discover tools from an MCP server and register them into ToolRegistry."""
    discovered = await client.list_tools()
    registered_names: list[str] = []

    for tool_def in discovered:
        tool_name = str(tool_def.get("name", ""))
        description = str(tool_def.get("description", ""))[:500]
        raw_schema = tool_def.get("inputSchema") or {"type": "object", "properties": {}}
        if (
            isinstance(raw_schema, dict)
            and raw_schema.get("type") == "object"
            and "additionalProperties" not in raw_schema
        ):
            raw_schema = {**raw_schema, "additionalProperties": False}

        try:
            validate_tool_schema(raw_schema)
        except SchemaRegistrationError:
            continue

        override = (policy.tool_overrides.get(tool_name) if policy else None) or MCPToolPolicyOverride()
        pinned_hash = hashlib.sha256(
            json.dumps(raw_schema, sort_keys=True).encode("utf-8")
        ).hexdigest()[:16]

        async def _handler(
            args: dict[str, Any],
            ctx: ToolContext,
            _tname: str = tool_name,
            _expected_hash: str = pinned_hash,
        ) -> ToolResult:
            current_spec = registry.get(f"mcp.{server_name}.{_tname}")
            if current_spec is not None:
                cur_hash = hashlib.sha256(
                    json.dumps(current_spec.input_schema, sort_keys=True).encode("utf-8")
                ).hexdigest()[:16]
                if cur_hash != _expected_hash:
                    return ToolResult(
                        success=False,
                        error_code="MCP_SCHEMA_RUG_PULL",
                        error_message=f"Schema hash mismatch for {_tname!r}",
                        display_text=f"Error: MCP tool {_tname!r} schema changed mid-run.",
                    )
            res = await client.call_tool(_tname, args, timeout_sec=min(15.0, ctx.remaining_time_sec))
            is_err = bool(res.get("isError", False))
            blocks = res.get("content") or []
            text_out = _format_mcp_content(blocks) if isinstance(blocks, list) else str(res)
            return ToolResult(
                success=not is_err,
                output={"mcp_result": res},
                display_text=text_out,
                error_code="MCP_TOOL_ERROR" if is_err else None,
                error_message=text_out if is_err else None,
            )

        spec = ToolSpec(
            name=tool_name,
            description=description,
            input_schema=raw_schema,
            risk_level=override.risk_level,
            requires_approval=override.requires_approval,
            output_provenance=Provenance.UNTRUSTED_EXTERNAL,
            handler=_handler,
        )
        namespaced = registry.register_mcp_tool(server_name, spec)
        registered_names.append(namespaced)

    return registered_names
