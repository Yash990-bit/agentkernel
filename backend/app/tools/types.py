from __future__ import annotations

import asyncio
import enum
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.db.models import Provenance

_TOOL_NAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{1,64}$")


class RiskLevel(enum.StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass
class ToolContext:
    """Execution context passed to every tool handler."""

    run_id: str
    workspace_dir: Path
    db_session: Any = None
    remaining_time_sec: float = 60.0
    taint_state: bool = False
    note_store: dict[str, str] = field(default_factory=dict)
    logger: Any = None
    abort_event: asyncio.Event | None = None


class ToolResult(BaseModel):
    """Normalized result returned by ToolRegistry.execute()."""

    success: bool
    output: dict[str, Any] | str = ""
    display_text: str = ""
    provenance: Provenance = Provenance.TRUSTED_SYSTEM
    is_truncated: bool = False
    full_output: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    latency_ms: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)


ToolHandler = Callable[[dict[str, Any], ToolContext], Awaitable[ToolResult]]


class ToolSpec(BaseModel):
    """Specification and handler for a registered tool."""

    model_config = {"arbitrary_types_allowed": True}

    name: str
    description: str
    input_schema: dict[str, Any]
    risk_level: RiskLevel = RiskLevel.LOW
    requires_approval: bool = False
    timeout_sec: float = 15.0
    max_output_chars: int = 16000
    source: str = "builtin"
    output_provenance: Provenance = Provenance.TRUSTED_SYSTEM
    allow_additional_properties: bool = False
    handler: ToolHandler

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not _TOOL_NAME_RE.match(v):
            raise ValueError(
                f"Invalid tool name {v!r}: must match ^[a-zA-Z0-9_.-]{{1,64}}$"
            )
        return v
