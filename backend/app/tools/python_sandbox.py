from __future__ import annotations

import asyncio
import contextlib
import resource
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.db.models import Provenance
from app.tools.registry import ToolRegistry
from app.tools.types import RiskLevel, ToolContext, ToolResult, ToolSpec

MAX_OUTPUT_BYTES = 16384  # 16 KB per stream
MAX_TIMEOUT_SEC = 15.0


def _prepare_workspace_mount(workspace_dir: Path) -> str:
    workspace_dir.mkdir(parents=True, exist_ok=True)
    return str(workspace_dir.resolve())


async def _read_capped(stream: asyncio.StreamReader | None, limit: int) -> bytes:
    if stream is None:
        return b""
    buf = bytearray()
    while len(buf) < limit:
        chunk = await stream.read(min(4096, limit - len(buf)))
        if not chunk:
            break
        buf.extend(chunk)
    return bytes(buf)


class DockerSandboxRunner:
    """Executes Python code inside an ephemeral, locked-down Docker container."""

    def __init__(self, image: str = "python:3.12-slim", memory_mb: int = 256) -> None:
        self._image = image
        self._memory_mb = memory_mb

    async def run(
        self,
        code: str,
        workspace_dir: Path,
        timeout_sec: float,
    ) -> dict[str, Any]:
        container_name = f"x2_sbx_{uuid.uuid4().hex[:12]}"
        resolved_ws = await asyncio.to_thread(_prepare_workspace_mount, workspace_dir)
        cmd = [
            "docker",
            "run",
            "--rm",
            "--name",
            container_name,
            "--network",
            "none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=64m",
            "--memory",
            f"{self._memory_mb}m",
            "--memory-swap",
            f"{self._memory_mb}m",
            "--cpus",
            "0.5",
            "--pids-limit",
            "64",
            "--user",
            "10001:10001",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges:true",
            "-v",
            f"{resolved_ws}:/workspace:ro",
            "-w",
            "/workspace",
            "-i",
            self._image,
            "python3",
            "-",
        ]
        start = time.monotonic()
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        timed_out = False
        stdout_b = b""
        stderr_b = b""
        try:
            if proc.stdin is not None:
                proc.stdin.write(code.encode("utf-8"))
                await proc.stdin.drain()
                proc.stdin.close()
            stdout_b, stderr_b = await asyncio.wait_for(
                asyncio.gather(
                    _read_capped(proc.stdout, MAX_OUTPUT_BYTES),
                    _read_capped(proc.stderr, MAX_OUTPUT_BYTES),
                ),
                timeout=timeout_sec,
            )
            await asyncio.wait_for(proc.wait(), timeout=2.0)
            exit_code = proc.returncode if proc.returncode is not None else -1
        except (TimeoutError, asyncio.CancelledError, Exception):
            timed_out = True
            exit_code = -1
            with contextlib.suppress(Exception):
                kill_proc = await asyncio.create_subprocess_exec(
                    "docker",
                    "rm",
                    "-f",
                    container_name,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                await asyncio.wait_for(kill_proc.wait(), timeout=3.0)
            with contextlib.suppress(ProcessLookupError):
                proc.kill()
            stderr_b = b"Execution timed out."

        elapsed_ms = int((time.monotonic() - start) * 1000)
        return {
            "exit_code": exit_code,
            "stdout": stdout_b[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace"),
            "stderr": stderr_b[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace"),
            "timed_out": timed_out,
            "elapsed_ms": elapsed_ms,
            "backend": "docker",
        }


class SubprocessFallbackRunner:
    """Dev-only fallback when Docker is unavailable and SANDBOX_ALLOW_SUBPROCESS_FALLBACK=true."""

    async def run(
        self,
        code: str,
        _workspace_dir: Path,
        timeout_sec: float,
    ) -> dict[str, Any]:
        def _preexec() -> None:
            with contextlib.suppress(ValueError, OSError):
                resource.setrlimit(
                    resource.RLIMIT_CPU, (int(timeout_sec) + 1, int(timeout_sec) + 1)
                )
            with contextlib.suppress(ValueError, OSError):
                resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))

        start = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="x2_fb_") as tmp_dir:
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                "-I",
                "-c",
                code,
                cwd=tmp_dir,
                env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                preexec_fn=_preexec,
            )
            timed_out = False
            try:
                stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout_sec)
                exit_code = proc.returncode if proc.returncode is not None else -1
            except TimeoutError:
                timed_out = True
                exit_code = -1
                with contextlib.suppress(ProcessLookupError):
                    proc.kill()
                stdout_b, stderr_b = b"", b"Execution timed out."

        elapsed_ms = int((time.monotonic() - start) * 1000)
        return {
            "exit_code": exit_code,
            "stdout": stdout_b[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace"),
            "stderr": stderr_b[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace"),
            "timed_out": timed_out,
            "elapsed_ms": elapsed_ms,
            "backend": "unisolated_fallback",
        }


async def python_exec_handler(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    code: str = args["code"]
    timeout_sec = min(float(args.get("timeout_sec", 10.0)), MAX_TIMEOUT_SEC)
    settings = get_settings()

    if settings.SANDBOX_MODE == "docker":
        runner: DockerSandboxRunner | SubprocessFallbackRunner = DockerSandboxRunner(
            image=settings.SANDBOX_DOCKER_IMAGE,
            memory_mb=settings.SANDBOX_MEMORY_MB,
        )
    elif settings.SANDBOX_ALLOW_SUBPROCESS_FALLBACK:
        if ctx.logger is not None:
            ctx.logger.warning("python_sandbox_unisolated_fallback", run_id=ctx.run_id)
        runner = SubprocessFallbackRunner()
    else:
        return ToolResult(
            success=False,
            error_code="SANDBOX_UNAVAILABLE",
            error_message="Docker sandbox is required and subprocess fallback is disabled.",
            display_text="Error: Python sandbox is unavailable.",
        )

    res = await runner.run(code, ctx.workspace_dir, timeout_sec)
    success = res["exit_code"] == 0 and not res["timed_out"]
    return ToolResult(
        success=success,
        output=res,
        display_text=res["stdout"] if success else (res["stderr"] or f"Exit code {res['exit_code']}"),
        error_code="SANDBOX_TIMEOUT" if res["timed_out"] else (None if success else "SANDBOX_ERROR"),
    )


def register_python_tools(registry: ToolRegistry) -> None:
    registry.register(
        ToolSpec(
            name="python_exec",
            description="Execute Python 3.12 code in an isolated, network-disabled sandbox.",
            input_schema={
                "type": "object",
                "properties": {
                    "code": {"type": "string", "minLength": 1},
                    "timeout_sec": {"type": "number", "minimum": 0.5, "maximum": MAX_TIMEOUT_SEC},
                },
                "required": ["code"],
                "additionalProperties": False,
            },
            risk_level=RiskLevel.MEDIUM,
            requires_approval=False,
            timeout_sec=MAX_TIMEOUT_SEC + 2.0,
            output_provenance=Provenance.UNTRUSTED_EXTERNAL,
            handler=python_exec_handler,
        )
    )
