from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
import pytest

from app.db.models import Provenance
from app.mcp.bridge import register_mcp_server_tools
from app.mcp.client import MCPClient
from app.mcp.protocol import MCPTransportError
from app.mcp.transports import HttpMCPTransport, StdioMCPTransport
from app.tools.registry import ToolRegistry
from app.tools.types import RiskLevel, ToolContext

DEMO_SERVER_PATH = Path(__file__).resolve().parents[2] / "mcp_demo_server" / "server.py"


async def test_mcp_stdio_handshake_discovery_and_env_isolation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_API_KEY", "sk-secret-must-not-leak-to-mcp")
    transport = StdioMCPTransport([sys.executable, str(DEMO_SERVER_PATH), "--transport", "stdio"])
    assert "LLM_API_KEY" not in transport._build_safe_env()

    client = MCPClient(transport)
    try:
        info = await client.initialize()
        assert info["serverInfo"]["name"] == "mcp-demo-server"

        reg = ToolRegistry()
        registered = await register_mcp_server_tools(reg, client, server_name="demo")
        assert set(registered) == {
            "mcp.demo.currency_convert",
            "mcp.demo.knowledge_lookup",
            "mcp.demo.send_ticket_notification",
        }

        # Default security: HIGH risk, requires_approval=True, untrusted_external provenance
        spec = reg.get("mcp.demo.send_ticket_notification")
        assert spec is not None
        assert spec.risk_level == RiskLevel.HIGH
        assert spec.requires_approval is True
        assert spec.output_provenance == Provenance.UNTRUSTED_EXTERNAL

        ctx = ToolContext(run_id="r1", workspace_dir=Path("/tmp"))
        res = await reg.execute(
            "mcp.demo.currency_convert",
            {"amount": 100, "from_currency": "USD", "to_currency": "EUR"},
            ctx,
        )
        assert res.success
        assert res.provenance == Provenance.UNTRUSTED_EXTERNAL
        assert "92.0 EUR" in res.display_text

        # Invalid args rejected by JSON Schema
        bad_res = await reg.execute("mcp.demo.currency_convert", {"amount": "bad"}, ctx)
        assert not bad_res.success
        assert bad_res.error_code == "SCHEMA_VALIDATION_ERROR"
    finally:
        await client.close()


async def test_mcp_http_transport_and_sse_parsing() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content.decode())
        method = body["method"]
        if method == "initialize":
            return httpx.Response(
                200,
                headers={"Content-Type": "application/json"},
                json={"jsonrpc": "2.0", "id": body["id"], "result": {"serverInfo": {"name": "http-demo"}}},
            )
        if method == "notifications/initialized":
            return httpx.Response(200, json={})
        if method == "tools/list":
            return httpx.Response(
                200,
                headers={"Content-Type": "text/event-stream"},
                text='data: {"jsonrpc": "2.0", "id": 2, "result": {"tools": []}}\n\n',
            )
        return httpx.Response(404)

    transport = HttpMCPTransport(
        url="http://127.0.0.1:8090/mcp",
        local_allowlist={"127.0.0.1:8090"},
        transport=httpx.MockTransport(handler),
    )
    client = MCPClient(transport)
    info = await client.initialize()
    assert info["serverInfo"]["name"] == "http-demo"
    tools = await client.list_tools()
    assert tools == []
    await client.close()


def test_mcp_stdio_blocks_unallowlisted_executable() -> None:
    with pytest.raises(MCPTransportError):
        StdioMCPTransport(["bash", "-c", "echo hi"])
