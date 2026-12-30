from __future__ import annotations

import contextlib
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from app.db.models import Provenance
from app.tools.registry import ToolRegistry
from app.tools.types import RiskLevel, ToolContext, ToolResult, ToolSpec

MAX_FILE_BYTES = 1024 * 1024  # 1 MB
MAX_WORKSPACE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_FILES_PER_RUN = 100
MAX_LIST_ENTRIES = 200
BLOCKED_EXTENSIONS = {".env", ".pem", ".key", ".p12", ".crt"}
BLOCKED_FILENAMES = {"id_rsa", "id_ed25519", "id_ecdsa", "id_dsa", "known_hosts"}


class PathSecurityError(ValueError):
    """Raised when a file path violates workspace isolation rules."""


def _ensure_workspace(workspace_dir: Path) -> Path:
    workspace_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(workspace_dir, 0o700)
    return workspace_dir.resolve()


def _resolve_safe_path(workspace_dir: Path, rel_path: str) -> Path:
    if not rel_path or "\x00" in rel_path:
        raise PathSecurityError("Path cannot be empty or contain null bytes.")
    if "\\" in rel_path:
        raise PathSecurityError("Backslashes are not permitted in paths.")
    if rel_path.startswith("/") or Path(rel_path).is_absolute():
        raise PathSecurityError("Absolute paths are not permitted.")
    if ".." in Path(rel_path).parts:
        raise PathSecurityError("Path traversal ('..') is not permitted.")

    root = _ensure_workspace(workspace_dir)
    candidate = root / rel_path

    # Check symlinks before/after resolve
    if candidate.is_symlink():
        resolved = candidate.resolve()
        if not resolved.is_relative_to(root):
            raise PathSecurityError("Symlink escapes run workspace.")
    else:
        resolved = candidate.resolve()

    if not resolved.is_relative_to(root):
        raise PathSecurityError("Resolved path escapes run workspace.")

    if (
        resolved.suffix.lower() in BLOCKED_EXTENSIONS
        or resolved.name.startswith(".env")
        or resolved.name in BLOCKED_FILENAMES
        or ".git" in resolved.parts
    ):
        raise PathSecurityError(f"Access to sensitive file {resolved.name!r} is blocked.")

    return resolved


def _workspace_stats(root: Path) -> tuple[int, int]:
    total_bytes = 0
    file_count = 0
    for p in root.rglob("*"):
        if p.is_file() and not p.is_symlink():
            file_count += 1
            total_bytes += p.stat().st_size
    return file_count, total_bytes


async def file_list_handler(_args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    root = _ensure_workspace(ctx.workspace_dir)
    entries: list[dict[str, Any]] = []
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            continue
        if p.is_file():
            st = p.stat()
            entries.append(
                {
                    "path": str(p.relative_to(root)),
                    "size_bytes": st.st_size,
                    "modified_ts": int(st.st_mtime),
                }
            )
            if len(entries) >= MAX_LIST_ENTRIES:
                break
    return ToolResult(
        success=True,
        output={"files": entries, "count": len(entries)},
        display_text=f"Listed {len(entries)} files in workspace.",
    )


async def file_read_handler(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    try:
        target = _resolve_safe_path(ctx.workspace_dir, args["path"])
    except PathSecurityError as exc:
        return ToolResult(
            success=False,
            error_code="PATH_SECURITY_ERROR",
            error_message=str(exc),
            display_text=f"Error: {exc}",
        )

    if not target.exists() or not target.is_file():
        return ToolResult(
            success=False,
            error_code="FILE_NOT_FOUND",
            error_message=f"File {args['path']!r} not found.",
            display_text=f"Error: File {args['path']!r} not found.",
        )

    raw_bytes = target.read_bytes()
    if len(raw_bytes) > MAX_FILE_BYTES:
        return ToolResult(
            success=False,
            error_code="FILE_TOO_LARGE",
            error_message=f"File exceeds {MAX_FILE_BYTES} bytes.",
            display_text=f"Error: File exceeds {MAX_FILE_BYTES} bytes.",
        )

    try:
        text_content = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return ToolResult(
            success=False,
            error_code="BINARY_FILE_REJECTED",
            error_message="Binary files cannot be read as UTF-8 text.",
            display_text="Error: Binary files cannot be read as UTF-8 text.",
        )

    lines = text_content.splitlines()
    start_line = max(1, int(args.get("start_line", 1)))
    max_lines = min(500, max(1, int(args.get("max_lines", 200))))
    sliced = "\n".join(lines[start_line - 1 : start_line - 1 + max_lines])
    return ToolResult(
        success=True,
        output={"path": args["path"], "content": sliced, "total_lines": len(lines)},
        display_text=sliced,
    )


async def file_write_handler(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    try:
        target = _resolve_safe_path(ctx.workspace_dir, args["path"])
    except PathSecurityError as exc:
        return ToolResult(
            success=False,
            error_code="PATH_SECURITY_ERROR",
            error_message=str(exc),
            display_text=f"Error: {exc}",
        )

    content: str = args["content"]
    mode: str = args.get("mode", "overwrite")
    encoded = content.encode("utf-8")

    if len(encoded) > MAX_FILE_BYTES:
        return ToolResult(
            success=False,
            error_code="FILE_TOO_LARGE",
            error_message=f"Content exceeds max file size ({MAX_FILE_BYTES} bytes).",
            display_text="Error: Content exceeds max file size.",
        )

    if mode == "create_only" and target.exists():
        return ToolResult(
            success=False,
            error_code="FILE_EXISTS",
            error_message=f"File {args['path']!r} already exists.",
            display_text=f"Error: File {args['path']!r} already exists.",
        )

    root = _ensure_workspace(ctx.workspace_dir)
    file_count, total_bytes = _workspace_stats(root)
    existing_size = target.stat().st_size if target.exists() else 0
    if not target.exists() and file_count >= MAX_FILES_PER_RUN:
        return ToolResult(
            success=False,
            error_code="WORKSPACE_QUOTA_EXCEEDED",
            error_message=f"Max file count ({MAX_FILES_PER_RUN}) reached.",
            display_text="Error: Workspace file count quota exceeded.",
        )
    if (total_bytes - existing_size + len(encoded)) > MAX_WORKSPACE_BYTES:
        return ToolResult(
            success=False,
            error_code="WORKSPACE_QUOTA_EXCEEDED",
            error_message=f"Workspace size quota ({MAX_WORKSPACE_BYTES} bytes) exceeded.",
            display_text="Error: Workspace size quota exceeded.",
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".tmp_write_")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(encoded)
        os.replace(tmp_name, target)
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise
    return ToolResult(
        success=True,
        output={"path": args["path"], "bytes_written": len(encoded)},
        display_text=f"Wrote {len(encoded)} bytes to {args['path']!r}.",
    )


async def file_search_handler(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    pattern: str = args["pattern"]
    is_regex: bool = bool(args.get("is_regex", False))
    if len(pattern) > 200:
        return ToolResult(
            success=False,
            error_code="INVALID_PATTERN",
            error_message="Search pattern exceeds 200 characters.",
            display_text="Error: Search pattern too long.",
        )

    compiled: re.Pattern[str] | None = None
    if is_regex:
        try:
            compiled = re.compile(pattern)
        except re.error as exc:
            return ToolResult(
                success=False,
                error_code="INVALID_PATTERN",
                error_message=f"Invalid regex: {exc}",
                display_text=f"Error: Invalid regex ({exc}).",
            )

    root = _ensure_workspace(ctx.workspace_dir)
    matches: list[dict[str, Any]] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.is_symlink() or p.stat().st_size > MAX_FILE_BYTES:
            continue
        try:
            lines = p.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        for idx, line in enumerate(lines, start=1):
            hit = bool(compiled.search(line)) if compiled else (pattern in line)
            if hit:
                matches.append(
                    {"path": str(p.relative_to(root)), "line": idx, "text": line[:200]}
                )
                if len(matches) >= 50:
                    return ToolResult(
                        success=True,
                        output={"matches": matches, "truncated": True},
                        display_text=f"Found 50+ matches for {pattern!r}.",
                    )

    return ToolResult(
        success=True,
        output={"matches": matches, "truncated": False},
        display_text=f"Found {len(matches)} matches for {pattern!r}.",
    )


async def file_delete_handler(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    try:
        target = _resolve_safe_path(ctx.workspace_dir, args["path"])
    except PathSecurityError as exc:
        return ToolResult(
            success=False,
            error_code="PATH_SECURITY_ERROR",
            error_message=str(exc),
            display_text=f"Error: {exc}",
        )

    if not target.exists() or not target.is_file():
        return ToolResult(
            success=False,
            error_code="FILE_NOT_FOUND",
            error_message=f"File {args['path']!r} not found.",
            display_text=f"Error: File {args['path']!r} not found.",
        )

    target.unlink()
    return ToolResult(
        success=True,
        output={"deleted": args["path"]},
        display_text=f"Deleted {args['path']!r}.",
    )


def register_file_tools(registry: ToolRegistry) -> None:
    """Register all 5 isolated workspace file tools."""
    registry.register(
        ToolSpec(
            name="file_list",
            description="List files in the run's isolated workspace.",
            input_schema={"type": "object", "properties": {}, "additionalProperties": False},
            risk_level=RiskLevel.LOW,
            requires_approval=False,
            output_provenance=Provenance.TRUSTED_USER,
            handler=file_list_handler,
        )
    )
    registry.register(
        ToolSpec(
            name="file_read",
            description="Read a UTF-8 text file slice from the run's isolated workspace.",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "minLength": 1},
                    "start_line": {"type": "integer", "minimum": 1},
                    "max_lines": {"type": "integer", "minimum": 1, "maximum": 500},
                },
                "required": ["path"],
                "additionalProperties": False,
            },
            risk_level=RiskLevel.LOW,
            requires_approval=False,
            output_provenance=Provenance.UNTRUSTED_EXTERNAL,
            handler=file_read_handler,
        )
    )
    registry.register(
        ToolSpec(
            name="file_write",
            description="Create or overwrite a UTF-8 text file in the run's isolated workspace.",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "minLength": 1},
                    "content": {"type": "string"},
                    "mode": {"type": "string", "enum": ["create_only", "overwrite"]},
                },
                "required": ["path", "content"],
                "additionalProperties": False,
            },
            risk_level=RiskLevel.MEDIUM,
            requires_approval=False,
            output_provenance=Provenance.TRUSTED_USER,
            handler=file_write_handler,
        )
    )
    registry.register(
        ToolSpec(
            name="file_search",
            description="Search for a literal string or regex across files in the run workspace.",
            input_schema={
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "minLength": 1},
                    "is_regex": {"type": "boolean"},
                },
                "required": ["pattern"],
                "additionalProperties": False,
            },
            risk_level=RiskLevel.LOW,
            requires_approval=False,
            output_provenance=Provenance.UNTRUSTED_EXTERNAL,
            handler=file_search_handler,
        )
    )
    registry.register(
        ToolSpec(
            name="file_delete",
            description="Delete a file from the run's isolated workspace (requires human approval).",
            input_schema={
                "type": "object",
                "properties": {"path": {"type": "string", "minLength": 1}},
                "required": ["path"],
                "additionalProperties": False,
            },
            risk_level=RiskLevel.HIGH,
            requires_approval=True,
            output_provenance=Provenance.TRUSTED_USER,
            handler=file_delete_handler,
        )
    )
