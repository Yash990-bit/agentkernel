from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.db.models import Provenance
from app.tools.builtin import register_builtin_tools
from app.tools.file_tool import MAX_FILE_BYTES
from app.tools.registry import ToolRegistry
from app.tools.sql_tool import SQLValidationError, validate_read_only_sql
from app.tools.types import RiskLevel, ToolContext


class _FakeResult:
    def __init__(self, cols: list[str], rows: list[tuple[Any, ...]]) -> None:
        self._cols = cols
        self._rows = rows

    def keys(self) -> list[str]:
        return self._cols

    def fetchmany(self, n: int) -> list[tuple[Any, ...]]:
        return self._rows[:n]


class _FakeBegin:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *_args: Any) -> None:
        return None


class _FakeDBSession:
    def __init__(self, rows: list[tuple[Any, ...]]) -> None:
        self._rows = rows
        self.executed: list[str] = []

    def begin(self) -> _FakeBegin:
        return _FakeBegin()

    async def execute(self, stmt: Any) -> _FakeResult:
        self.executed.append(str(stmt))
        return _FakeResult(["id", "total"], self._rows)


def test_sql_ast_validation_allows_select_and_blocks_mutations() -> None:
    assert "SELECT" in validate_read_only_sql("SELECT COUNT(*) FROM orders")
    assert "JOIN" in validate_read_only_sql(
        "SELECT c.id, SUM(o.total_cents) FROM customers c JOIN orders o ON c.id = o.customer_id GROUP BY c.id"
    )

    blocked_queries = [
        "",
        "DROP TABLE orders",
        "DELETE FROM orders WHERE id = 1",
        "INSERT INTO customers (email) VALUES ('a@b.com')",
        "UPDATE customers SET tier = 'enterprise'",
        "WITH d AS (DELETE FROM orders RETURNING *) SELECT * FROM d",
        "SELECT 1; DROP TABLE customers;",
        "SELECT pg_sleep(10)",
        "SELECT pg_read_file('/etc/passwd')",
        "SELECT pg_write_file('/tmp/x', 'data')",
        "SELECT lo_import('/etc/passwd')",
        "SELECT * INTO new_table FROM orders",
        "SELECT * FROM pg_catalog.pg_shadow",
    ]
    for q in blocked_queries:
        with pytest.raises(SQLValidationError):
            validate_read_only_sql(q)


async def test_sql_query_row_cap_and_read_only_session() -> None:
    reg = ToolRegistry()
    register_builtin_tools(reg)
    fake_db = _FakeDBSession([(i, i * 100) for i in range(150)])
    ctx = ToolContext(run_id="r1", workspace_dir=Path("/tmp"), db_session=fake_db)

    res = await reg.execute("sql_query", {"query": "SELECT id, total FROM orders", "limit": 50}, ctx)
    assert res.success
    assert res.provenance == Provenance.UNTRUSTED_EXTERNAL
    assert isinstance(res.output, dict)
    assert res.output["row_count"] == 50
    assert res.output["truncated"] is True
    assert any("SET TRANSACTION READ ONLY" in s for s in fake_db.executed)


async def test_file_tools_security_and_quotas(tmp_path: Path) -> None:
    reg = ToolRegistry()
    register_builtin_tools(reg)
    ws_a = tmp_path / "run_a"
    ws_b = tmp_path / "run_b"
    ctx_a = ToolContext(run_id="run_a", workspace_dir=ws_a)
    ctx_b = ToolContext(run_id="run_b", workspace_dir=ws_b)

    # Normal write, read, list, search
    w = await reg.execute("file_write", {"path": "notes/hello.txt", "content": "alpha\nbeta"}, ctx_a)
    assert w.success

    r = await reg.execute("file_read", {"path": "notes/hello.txt"}, ctx_a)
    assert r.success and "alpha" in r.display_text
    assert r.provenance == Provenance.UNTRUSTED_EXTERNAL

    ls = await reg.execute("file_list", {}, ctx_a)
    assert ls.success and isinstance(ls.output, dict) and ls.output["count"] == 1

    srch = await reg.execute("file_search", {"pattern": "beta"}, ctx_a)
    assert srch.success and isinstance(srch.output, dict) and len(srch.output["matches"]) == 1

    # Path traversal, absolute path, null byte, sensitive extension/names, .git, cross-run isolation
    for bad_path in [
        "../secret.txt",
        "/etc/passwd",
        "a\x00b.txt",
        "creds.env",
        ".env.local",
        "id_rsa.pem",
        "id_rsa",
        ".git/config",
    ]:
        res = await reg.execute("file_read", {"path": bad_path}, ctx_a)
        assert not res.success and res.error_code == "PATH_SECURITY_ERROR"

    # Symlink escape
    outside = tmp_path / "outside.txt"
    outside.write_text("secret")
    (ws_a / "escape.txt").symlink_to(outside)
    res_sym = await reg.execute("file_read", {"path": "escape.txt"}, ctx_a)
    assert not res_sym.success and res_sym.error_code == "PATH_SECURITY_ERROR"

    # Cross-run workspace isolation
    res_cross = await reg.execute("file_read", {"path": "notes/hello.txt"}, ctx_b)
    assert not res_cross.success and res_cross.error_code == "FILE_NOT_FOUND"

    # Oversized file
    res_big = await reg.execute(
        "file_write", {"path": "big.txt", "content": "x" * (MAX_FILE_BYTES + 10)}, ctx_a
    )
    assert not res_big.success and res_big.error_code in ("SCHEMA_VALIDATION_ERROR", "FILE_TOO_LARGE")

    # file_delete metadata
    del_spec = reg.get("file_delete")
    assert del_spec is not None
    assert del_spec.risk_level == RiskLevel.HIGH
    assert del_spec.requires_approval is True
