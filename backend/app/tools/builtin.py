from __future__ import annotations

from app.tools.file_tool import register_file_tools
from app.tools.notes import register_notes_tools
from app.tools.registry import ToolRegistry
from app.tools.sql_tool import register_sql_tools


def register_builtin_tools(registry: ToolRegistry) -> None:
    """Register all built-in X2 tools (notes, SQL, file)."""
    register_notes_tools(registry)
    register_sql_tools(registry)
    register_file_tools(registry)
