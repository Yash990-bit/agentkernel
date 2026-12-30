from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.db.models import Provenance
from app.tools.registry import ToolRegistry
from app.tools.types import RiskLevel, ToolContext, ToolResult, ToolSpec

MAX_NOTE_CHARS = 2000
MAX_NOTES_PER_RUN = 25


def _get_notes_meta(ctx: ToolContext) -> dict[str, dict[str, str]]:
    """Store note metadata (provenance, updated_at) alongside ctx.note_store."""
    meta = getattr(ctx, "_notes_meta", None)
    if meta is None:
        meta = {}
        ctx._notes_meta = meta  # type: ignore[attr-defined]
    return meta


async def notes_save_handler(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    key: str = args["key"]
    content: str = args["content"]

    if len(content) > MAX_NOTE_CHARS:
        return ToolResult(
            success=False,
            error_code="NOTE_TOO_LONG",
            error_message=f"Note content exceeds {MAX_NOTE_CHARS} characters.",
            display_text=f"Error: Note content exceeds {MAX_NOTE_CHARS} characters.",
        )

    if key not in ctx.note_store and len(ctx.note_store) >= MAX_NOTES_PER_RUN:
        return ToolResult(
            success=False,
            error_code="NOTE_QUOTA_EXCEEDED",
            error_message=f"Maximum of {MAX_NOTES_PER_RUN} notes per run reached.",
            display_text=f"Error: Maximum of {MAX_NOTES_PER_RUN} notes per run reached.",
        )

    prov = Provenance.UNTRUSTED_EXTERNAL if ctx.taint_state else Provenance.TRUSTED_SYSTEM
    ctx.note_store[key] = content
    meta = _get_notes_meta(ctx)
    meta[key] = {
        "provenance": prov.value,
        "updated_at": datetime.now(UTC).isoformat(),
    }

    return ToolResult(
        success=True,
        output={"key": key, "bytes": len(content.encode("utf-8")), "provenance": prov.value},
        display_text=f"Saved note {key!r} (provenance={prov.value}).",
    )


async def notes_list_handler(_args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    meta = _get_notes_meta(ctx)
    items = [
        {
            "key": k,
            "byte_length": len(v.encode("utf-8")),
            "provenance": meta.get(k, {}).get("provenance", Provenance.TRUSTED_SYSTEM.value),
            "updated_at": meta.get(k, {}).get("updated_at", ""),
        }
        for k, v in sorted(ctx.note_store.items())
    ]
    return ToolResult(
        success=True,
        output={"notes": items},
        display_text=f"Found {len(items)} notes: {[i['key'] for i in items]}",
    )


async def notes_read_handler(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    key: str | None = args.get("key")
    if key is not None:
        if key not in ctx.note_store:
            return ToolResult(
                success=False,
                error_code="NOTE_NOT_FOUND",
                error_message=f"Note {key!r} not found.",
                display_text=f"Error: Note {key!r} not found.",
            )
        return ToolResult(
            success=True,
            output={"key": key, "content": ctx.note_store[key]},
            display_text=f"[{key}]: {ctx.note_store[key]}",
        )

    return ToolResult(
        success=True,
        output={"notes": dict(ctx.note_store)},
        display_text=f"Read {len(ctx.note_store)} notes.",
    )


async def notes_delete_handler(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    key: str = args["key"]
    if key not in ctx.note_store:
        return ToolResult(
            success=False,
            error_code="NOTE_NOT_FOUND",
            error_message=f"Note {key!r} not found.",
            display_text=f"Error: Note {key!r} not found.",
        )
    ctx.note_store.pop(key, None)
    _get_notes_meta(ctx).pop(key, None)
    return ToolResult(
        success=True,
        output={"deleted": key},
        display_text=f"Deleted note {key!r}.",
    )


def register_notes_tools(registry: ToolRegistry) -> None:
    """Register all 4 run-scoped Saved Notes tools."""
    specs = [
        ToolSpec(
            name="notes_save",
            description="Save or update a persistent note for this run (max 2000 chars, max 25 notes).",
            input_schema={
                "type": "object",
                "properties": {
                    "key": {"type": "string", "minLength": 1, "maxLength": 128},
                    "content": {"type": "string"},
                },
                "required": ["key", "content"],
                "additionalProperties": False,
            },
            risk_level=RiskLevel.LOW,
            requires_approval=False,
            handler=notes_save_handler,
        ),
        ToolSpec(
            name="notes_list",
            description="List all saved note keys, sizes, provenance, and timestamps for this run.",
            input_schema={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            risk_level=RiskLevel.LOW,
            requires_approval=False,
            handler=notes_list_handler,
        ),
        ToolSpec(
            name="notes_read",
            description="Read a specific saved note by key, or omit key to read all notes.",
            input_schema={
                "type": "object",
                "properties": {
                    "key": {"type": "string", "minLength": 1, "maxLength": 128},
                },
                "additionalProperties": False,
            },
            risk_level=RiskLevel.LOW,
            requires_approval=False,
            handler=notes_read_handler,
        ),
        ToolSpec(
            name="notes_delete",
            description="Delete a saved note by key.",
            input_schema={
                "type": "object",
                "properties": {
                    "key": {"type": "string", "minLength": 1, "maxLength": 128},
                },
                "required": ["key"],
                "additionalProperties": False,
            },
            risk_level=RiskLevel.LOW,
            requires_approval=False,
            handler=notes_delete_handler,
        ),
    ]
    for spec in specs:
        registry.register(spec)
