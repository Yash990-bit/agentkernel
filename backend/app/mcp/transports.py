from __future__ import annotations

import asyncio
import contextlib
import json
import os
from collections import deque
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlparse

import httpx

from app.mcp.protocol import (
    JsonRpcNotification,
    JsonRpcRequest,
    JsonRpcResponse,
    MCPProtocolError,
    MCPTransportError,
)
from app.tools.web_fetch_tool import SSRFError, validate_url_ssrf

ALLOWED_STDIO_EXECUTABLES = {"python", "python3", "node", "npx", "uvx"}
SAFE_ENV_KEYS = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR")
MAX_LINE_BYTES = 1024 * 1024  # 1 MB


class MCPTransport(Protocol):
    @property
    def is_connected(self) -> bool: ...

    async def connect(self) -> None: ...

    async def send_request(
        self, req: JsonRpcRequest, timeout_sec: float = 15.0
    ) -> JsonRpcResponse: ...

    async def send_notification(self, notif: JsonRpcNotification) -> None: ...

    async def close(self) -> None: ...


class StdioMCPTransport:
    """Spawns an allowlisted MCP server subprocess with a stripped environment."""

    def __init__(
        self,
        command: list[str],
        cwd: Path | None = None,
        extra_safe_env: dict[str, str] | None = None,
    ) -> None:
        if not command:
            raise ValueError("MCP stdio command cannot be empty")
        exe_name = Path(command[0]).name
        if exe_name not in ALLOWED_STDIO_EXECUTABLES and not exe_name.startswith("python3."):
            raise MCPTransportError(f"Executable {command[0]!r} is not in MCP allowlist.")
        self._command = command
        self._cwd = cwd
        self._extra_safe_env = extra_safe_env or {}
        self._proc: asyncio.subprocess.Process | None = None
        self._lock = asyncio.Lock()
        self._stderr_buf: deque[str] = deque(maxlen=20)
        self._stderr_task: asyncio.Task[None] | None = None

    @property
    def is_connected(self) -> bool:
        return self._proc is not None and self._proc.returncode is None

    def _build_safe_env(self) -> dict[str, str]:
        env = {k: os.environ[k] for k in SAFE_ENV_KEYS if k in os.environ}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.update(self._extra_safe_env)
        return env

    async def _drain_stderr(self) -> None:
        if self._proc is None or self._proc.stderr is None:
            return
        while True:
            line = await self._proc.stderr.readline()
            if not line:
                break
            self._stderr_buf.append(line.decode("utf-8", errors="replace").rstrip()[:200])

    async def connect(self) -> None:
        if self.is_connected:
            return
        self._proc = await asyncio.create_subprocess_exec(
            *self._command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(self._cwd) if self._cwd else None,
            env=self._build_safe_env(),
            limit=MAX_LINE_BYTES,
        )
        self._stderr_task = asyncio.create_task(self._drain_stderr())

    async def send_request(
        self, req: JsonRpcRequest, timeout_sec: float = 15.0
    ) -> JsonRpcResponse:
        if not self.is_connected or self._proc is None:
            raise MCPTransportError("StdioMCPTransport is not connected")
        assert self._proc.stdin is not None and self._proc.stdout is not None

        payload = (req.model_dump_json() + "\n").encode("utf-8")
        async with self._lock:
            try:
                self._proc.stdin.write(payload)
                await self._proc.stdin.drain()
                raw_line = await asyncio.wait_for(
                    self._proc.stdout.readline(), timeout=timeout_sec
                )
            except TimeoutError as exc:
                raise MCPTransportError(
                    f"MCP stdio request {req.method!r} timed out after {timeout_sec}s"
                ) from exc
            except (BrokenPipeError, ConnectionResetError, OSError) as exc:
                raise MCPTransportError(f"MCP stdio pipe error: {exc}") from exc

        if not raw_line:
            stderr_snip = " | ".join(self._stderr_buf)
            raise MCPTransportError(f"MCP server closed stdout unexpectedly. {stderr_snip}")

        try:
            data = json.loads(raw_line.decode("utf-8"))
            resp = JsonRpcResponse.model_validate(data)
        except Exception as exc:
            raise MCPProtocolError(-32700, f"Invalid JSON-RPC response: {exc}") from exc

        if resp.error is not None:
            raise MCPProtocolError(resp.error.code, resp.error.message, resp.error.data)
        return resp

    async def send_notification(self, notif: JsonRpcNotification) -> None:
        if not self.is_connected or self._proc is None or self._proc.stdin is None:
            raise MCPTransportError("StdioMCPTransport is not connected")
        payload = (notif.model_dump_json() + "\n").encode("utf-8")
        async with self._lock:
            self._proc.stdin.write(payload)
            await self._proc.stdin.drain()

    async def close(self) -> None:
        if self._stderr_task is not None:
            self._stderr_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._stderr_task
            self._stderr_task = None
        if self._proc is None:
            return
        if self._proc.returncode is None:
            self._proc.terminate()
            try:
                await asyncio.wait_for(self._proc.wait(), timeout=2.0)
            except TimeoutError:
                self._proc.kill()
                await self._proc.wait()
        self._proc = None


class HttpMCPTransport:
    """Streamable HTTP / JSON-RPC POST client for MCP servers."""

    def __init__(
        self,
        url: str,
        headers: dict[str, str] | None = None,
        local_allowlist: set[str] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._url = url
        self._headers = headers or {}
        self._local_allowlist = local_allowlist or set()
        self._transport = transport
        self._client: httpx.AsyncClient | None = None

    @property
    def is_connected(self) -> bool:
        return self._client is not None

    async def connect(self) -> None:
        try:
            self._pinned_url, self._orig_host = validate_url_ssrf(
                self._url, local_allowlist=self._local_allowlist
            )
        except SSRFError as exc:
            raise MCPTransportError(f"MCP HTTP URL blocked by SSRF policy: {exc}") from exc
        if self._client is None:
            self._client = httpx.AsyncClient(
                trust_env=False,
                follow_redirects=False,
                transport=self._transport,
            )

    async def send_request(
        self, req: JsonRpcRequest, timeout_sec: float = 15.0
    ) -> JsonRpcResponse:
        if self._client is None:
            await self.connect()
        assert self._client is not None

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Host": self._orig_host,
            **self._headers,
        }
        is_https = urlparse(self._pinned_url).scheme.lower() == "https"
        ext = {"sni_hostname": self._orig_host} if is_https else None
        try:
            r = await self._client.post(
                self._pinned_url,
                json=req.model_dump(),
                headers=headers,
                extensions=ext,
                timeout=timeout_sec,
            )
        except httpx.TimeoutException as exc:
            raise MCPTransportError(f"MCP HTTP request timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            raise MCPTransportError(f"MCP HTTP error: {exc}") from exc

        if r.status_code >= 400:
            raise MCPTransportError(f"MCP HTTP {r.status_code}: {r.text[:200]}")

        ctype = (r.headers.get("content-type") or "").lower()
        data = self._parse_sse_json(r.text) if "text/event-stream" in ctype else r.json()

        resp = JsonRpcResponse.model_validate(data)
        if resp.error is not None:
            raise MCPProtocolError(resp.error.code, resp.error.message, resp.error.data)
        return resp

    @staticmethod
    def _parse_sse_json(body: str) -> dict[str, Any]:
        for line in body.splitlines():
            if line.startswith("data:"):
                payload = line[5:].strip()
                if payload:
                    return dict(json.loads(payload))
        raise MCPProtocolError(-32700, "Empty SSE response from MCP server")

    async def send_notification(self, notif: JsonRpcNotification) -> None:
        if self._client is None:
            await self.connect()
        assert self._client is not None
        await self._client.post(
            self._url,
            json=notif.model_dump(),
            headers={"Content-Type": "application/json", **self._headers},
            timeout=5.0,
        )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
