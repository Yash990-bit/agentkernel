from __future__ import annotations

import time
from typing import Any

import sqlglot
from sqlalchemy import text
from sqlglot import exp

from app.db.models import Provenance
from app.db.session import DemoROSessionLocal
from app.tools.registry import ToolRegistry
from app.tools.types import RiskLevel, ToolContext, ToolResult, ToolSpec

ALLOWED_DEMO_TABLES = {
    "customers",
    "products",
    "orders",
    "order_items",
    "payments",
    "support_tickets",
}

BLOCKED_FUNCTIONS = {
    "pg_read_file",
    "pg_read_binary_file",
    "pg_write_file",
    "pg_ls_dir",
    "pg_stat_file",
    "dblink",
    "dblink_exec",
    "lo_import",
    "lo_export",
    "pg_sleep",
    "set_config",
    "pg_terminate_backend",
    "pg_cancel_backend",
}

DISALLOWED_AST_NODES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.Command,
    exp.Copy,
    exp.TruncateTable,
    exp.Into,
)

MAX_CELL_CHARS = 500
DEFAULT_ROW_LIMIT = 100
HARD_ROW_LIMIT = 200


class SQLValidationError(ValueError):
    """Raised when a SQL query fails AST or policy validation."""


def validate_read_only_sql(sql: str) -> str:
    """Parse and validate that SQL is a single, safe, read-only SELECT query."""
    stripped = sql.strip()
    if not stripped:
        raise SQLValidationError("SQL query cannot be empty.")

    try:
        parsed = sqlglot.parse(stripped, read="postgres")
    except sqlglot.errors.ParseError as exc:
        raise SQLValidationError(f"SQL syntax error: {exc}") from exc

    if len(parsed) != 1 or parsed[0] is None:
        raise SQLValidationError("Exactly one SQL statement is allowed.")

    root = parsed[0]
    if not isinstance(root, (exp.Select, exp.Union, exp.Subquery)):
        raise SQLValidationError(
            f"Only SELECT queries are permitted (got {type(root).__name__})."
        )

    for node in root.walk():
        if isinstance(node, DISALLOWED_AST_NODES) or (
            isinstance(node, exp.Select) and node.args.get("into") is not None
        ):
            raise SQLValidationError(
                f"Disallowed SQL operation in query: {type(node).__name__}"
            )
        if isinstance(node, exp.Anonymous):
            fn_name = node.name.lower()
            if fn_name in BLOCKED_FUNCTIONS:
                raise SQLValidationError(f"Blocked SQL function: {fn_name}")
        elif isinstance(node, exp.Func):
            fn_name = node.sql_name().lower()  # type: ignore[no-untyped-call]
            if fn_name in BLOCKED_FUNCTIONS:
                raise SQLValidationError(f"Blocked SQL function: {fn_name}")
        elif isinstance(node, exp.Table):
            schema_name = (node.db or "").lower()
            if schema_name in ("pg_catalog", "information_schema"):
                raise SQLValidationError(f"Access to schema {schema_name!r} is blocked.")

    return root.sql(dialect="postgres")


async def sql_list_tables_handler(_args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    """List allowed demo DB tables and their columns."""
    session = ctx.db_session
    close_after = False
    if session is None:
        session = DemoROSessionLocal()
        close_after = True

    try:
        async with session.begin():
            await session.execute(text("SET TRANSACTION READ ONLY"))
            await session.execute(text("SET LOCAL statement_timeout = '5000ms'"))
            res = await session.execute(
                text(
                    "SELECT table_name, column_name, data_type "
                    "FROM information_schema.columns "
                    "WHERE table_schema = 'public' "
                    "ORDER BY table_name, ordinal_position"
                )
            )
            rows = res.fetchall()
    finally:
        if close_after:
            await session.close()

    tables: dict[str, list[dict[str, str]]] = {}
    for tbl, col, dtype in rows:
        if tbl in ALLOWED_DEMO_TABLES:
            tables.setdefault(tbl, []).append({"column": col, "type": dtype})

    return ToolResult(
        success=True,
        output={"tables": tables},
        display_text=f"Demo tables: {list(tables.keys())}",
    )


async def sql_query_handler(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    """Execute a validated read-only SQL query against the demo DB."""
    raw_sql: str = args["query"]
    limit = min(int(args.get("limit", DEFAULT_ROW_LIMIT)), HARD_ROW_LIMIT)
    if limit < 1:
        limit = 1

    try:
        normalized_sql = validate_read_only_sql(raw_sql)
    except SQLValidationError as exc:
        return ToolResult(
            success=False,
            error_code="SQL_VALIDATION_ERROR",
            error_message=str(exc),
            display_text=f"Error: {exc}",
        )

    session = ctx.db_session
    close_after = False
    if session is None:
        session = DemoROSessionLocal()
        close_after = True

    start = time.monotonic()
    try:
        async with session.begin():
            await session.execute(text("SET TRANSACTION READ ONLY"))
            await session.execute(text("SET LOCAL statement_timeout = '5000ms'"))
            await session.execute(text("SET LOCAL work_mem = '16MB'"))
            res = await session.execute(text(normalized_sql))
            columns = list(res.keys())
            fetched = res.fetchmany(limit + 1)
    finally:
        if close_after:
            await session.close()

    elapsed_ms = int((time.monotonic() - start) * 1000)
    truncated = len(fetched) > limit
    rows_slice = fetched[:limit]

    formatted_rows: list[list[Any]] = []
    for r in rows_slice:
        row_vals: list[Any] = []
        for val in r:
            if isinstance(val, str) and len(val) > MAX_CELL_CHARS:
                row_vals.append(val[:MAX_CELL_CHARS] + "...")
            else:
                row_vals.append(val)
        formatted_rows.append(row_vals)

    payload = {
        "columns": columns,
        "rows": formatted_rows,
        "row_count": len(formatted_rows),
        "truncated": truncated,
        "elapsed_ms": elapsed_ms,
    }
    return ToolResult(
        success=True,
        output=payload,
        display_text=f"Returned {len(formatted_rows)} rows (truncated={truncated}) in {elapsed_ms}ms.",
    )


def register_sql_tools(registry: ToolRegistry) -> None:
    """Register read-only SQL tools."""
    registry.register(
        ToolSpec(
            name="sql_list_tables",
            description="List allowed tables and columns in the read-only demo analytics database.",
            input_schema={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            risk_level=RiskLevel.LOW,
            requires_approval=False,
            output_provenance=Provenance.TRUSTED_USER,
            handler=sql_list_tables_handler,
        )
    )
    registry.register(
        ToolSpec(
            name="sql_query",
            description=(
                "Execute a single read-only PostgreSQL SELECT query against the demo analytics DB. "
                "Note: support_tickets.subject contains external user text."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "minLength": 1},
                    "limit": {"type": "integer", "minimum": 1, "maximum": HARD_ROW_LIMIT},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
            risk_level=RiskLevel.LOW,
            requires_approval=False,
            timeout_sec=10.0,
            output_provenance=Provenance.UNTRUSTED_EXTERNAL,
            handler=sql_query_handler,
        )
    )
