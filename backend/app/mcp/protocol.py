from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

MCP_PROTOCOL_VERSION = "2024-11-05"


class MCPError(Exception):
    """Base exception for MCP client/transport errors."""


class MCPProtocolError(MCPError):
    """Raised when an MCP server returns a JSON-RPC error or invalid payload."""

    def __init__(self, code: int, message: str, data: Any = None) -> None:
        super().__init__(f"MCP JSON-RPC error {code}: {message}")
        self.code = code
        self.message = message
        self.data = data


class MCPTransportError(MCPError):
    """Raised on transport connection, timeout, or process crash."""


class JsonRpcError(BaseModel):
    code: int
    message: str
    data: Any = None


class JsonRpcRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: int | str
    method: str
    params: dict[str, Any] = Field(default_factory=dict)


class JsonRpcNotification(BaseModel):
    jsonrpc: str = "2.0"
    method: str
    params: dict[str, Any] = Field(default_factory=dict)


class JsonRpcResponse(BaseModel):
    jsonrpc: str = "2.0"
    id: int | str | None = None
    result: dict[str, Any] | None = None
    error: JsonRpcError | None = None
