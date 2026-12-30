from __future__ import annotations

from app.tools.file_tool import register_file_tools
from app.tools.notes import register_notes_tools
from app.tools.python_sandbox import register_python_tools
from app.tools.registry import ToolRegistry
from app.tools.sql_tool import register_sql_tools
from app.tools.web_fetch_tool import register_web_fetch_tools


def register_builtin_tools(registry: ToolRegistry) -> None:
    """Register all built-in X2 tools (notes, SQL, file, web_fetch, python_exec)."""
    register_notes_tools(registry)
    register_sql_tools(registry)
    register_file_tools(registry)
    register_web_fetch_tools(registry)
    register_python_tools(registry)
