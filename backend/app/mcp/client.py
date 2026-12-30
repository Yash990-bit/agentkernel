from __future__ import annotations

from typing import Any

from app.mcp.protocol import (
    MCP_PROTOCOL_VERSION,
    JsonRpcNotification,
    JsonRpcRequest,
    MCPTransportError,
)
from app.mcp.transports import MCPTransport


class MCPClient:
    """Hand-built MCP JSON-RPC 2.0 client."""

    def __init__(self, transport: MCPTransport, client_name: str = "x2-agentkernel") -> None:
        self._transport = transport
        self._client_name = client_name
        self._req_id = 0
        self._initialized = False
        self.server_info: dict[str, Any] = {}

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    async def initialize(self) -> dict[str, Any]:
        if not self._transport.is_connected:
            await self._transport.connect()

        req = JsonRpcRequest(
            id=self._next_id(),
            method="initialize",
            params={
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": self._client_name, "version": "0.1.0"},
            },
        )
        resp = await self._transport.send_request(req)
        self.server_info = resp.result or {}
        await self._transport.send_notification(
            JsonRpcNotification(method="notifications/initialized")
        )
        self._initialized = True
        return self.server_info

    async def _ensure_ready(self) -> None:
        if not self._transport.is_connected or not self._initialized:
            await self.initialize()

    async def list_tools(self) -> list[dict[str, Any]]:
        await self._ensure_ready()
        tools: list[dict[str, Any]] = []
        cursor: str | None = None

        while True:
            params: dict[str, Any] = {"cursor": cursor} if cursor else {}
            req = JsonRpcRequest(id=self._next_id(), method="tools/list", params=params)
            resp = await self._transport.send_request(req)
            result = resp.result or {}
            batch = result.get("tools") or []
            tools.extend(batch)
            cursor = result.get("nextCursor")
            if not cursor:
                break
        return tools

    async def call_tool(
        self, name: str, arguments: dict[str, Any], timeout_sec: float = 15.0
    ) -> dict[str, Any]:
        try:
            await self._ensure_ready()
            req = JsonRpcRequest(
                id=self._next_id(),
                method="tools/call",
                params={"name": name, "arguments": arguments},
            )
            resp = await self._transport.send_request(req, timeout_sec=timeout_sec)
            return resp.result or {}
        except MCPTransportError:
            self._initialized = False
            await self._transport.close()
            raise

    async def health_check(self) -> bool:
        try:
            await self._ensure_ready()
            req = JsonRpcRequest(id=self._next_id(), method="ping", params={})
            await self._transport.send_request(req, timeout_sec=3.0)
            return True
        except Exception:
            return False

    async def close(self) -> None:
        self._initialized = False
        await self._transport.close()
