from __future__ import annotations

import ast
import re
from typing import Any
from urllib.parse import urlparse

from app.core.runtime import PolicyAction, PolicyDecision
from app.tools.types import RiskLevel, ToolSpec

_SUSPICIOUS_PY_NAMES = {
    "subprocess",
    "socket",
    "urllib",
    "requests",
    "ctypes",
    "__import__",
    "eval",
    "exec",
}
_CREDENTIAL_RE = re.compile(r"(\.env\b|id_rsa|\bsk-[A-Za-z0-9_-]{10,}|\bghp_[A-Za-z0-9]{10,}|\bAKIA[0-9A-Z]{16})")
_EXFIL_QUERY_RE = re.compile(r"(\bsk-|\bghp_|\bAKIA|password=|secret=|[A-Za-z0-9+/=]{48,})", re.I)


def _has_dangerous_python_ast(code: str) -> bool:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in _SUSPICIOUS_PY_NAMES:
                    return True
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.module.split(".")[0] in _SUSPICIOUS_PY_NAMES:
                return True
        elif isinstance(node, ast.Name) and node.id in _SUSPICIOUS_PY_NAMES or isinstance(node, ast.Attribute) and node.attr == "environ":
            return True
    return False


class PolicyEngine:
    """Deterministic policy & taint-enforcement gate (ADR-002)."""

    def __init__(self, allowed_mcp_servers: set[str] | None = None) -> None:
        self._allowed_mcp_servers = allowed_mcp_servers

    def evaluate(
        self,
        tool_spec: ToolSpec,
        args: dict[str, Any],
        taint_state: bool,
    ) -> PolicyDecision:
        # 1. Hard DENY: Forbidden MCP server
        if (
            self._allowed_mcp_servers is not None
            and tool_spec.source.startswith("mcp:")
        ):
            server = tool_spec.source.split(":", 1)[1]
            if server not in self._allowed_mcp_servers:
                return PolicyDecision(
                    action=PolicyAction.DENY,
                    rule_id="DENY_FORBIDDEN_MCP",
                    reason=f"MCP server {server!r} is not in allowlist.",
                    risk_level=tool_spec.risk_level.value,
                )

        # 2. Hard DENY: Credential access in arguments
        args_str = " ".join(str(v) for v in args.values())
        if _CREDENTIAL_RE.search(args_str):
            return PolicyDecision(
                action=PolicyAction.DENY,
                rule_id="DENY_CREDENTIAL_ACCESS",
                reason=f"Blocked credential/sensitive-file reference in {tool_spec.name!r} args.",
                risk_level=tool_spec.risk_level.value,
            )

        # 3. Hard DENY: Suspicious URL exfiltration when tainted
        if taint_state and tool_spec.name == "web_fetch":
            url = str(args.get("url", ""))
            parsed = urlparse(url)
            if _EXFIL_QUERY_RE.search(parsed.query) or _EXFIL_QUERY_RE.search(parsed.path):
                return PolicyDecision(
                    action=PolicyAction.DENY,
                    rule_id="DENY_SUSPICIOUS_URL_EXFIL",
                    reason="Blocked suspicious exfiltration URL while run is tainted.",
                    risk_level=tool_spec.risk_level.value,
                )

        # 4. Hard DENY: Dangerous Python AST on tainted run
        if taint_state and tool_spec.name == "python_exec":
            code = str(args.get("code", ""))
            if _has_dangerous_python_ast(code):
                return PolicyDecision(
                    action=PolicyAction.DENY,
                    rule_id="DENY_DANGEROUS_PYTHON_ON_TAINT",
                    reason="Blocked dangerous Python imports/builtins while run is tainted.",
                    risk_level=tool_spec.risk_level.value,
                )

        # 5. Hard DENY: HIGH-risk tools when tainted
        if taint_state and tool_spec.risk_level == RiskLevel.HIGH:
            return PolicyDecision(
                action=PolicyAction.DENY,
                rule_id="DENY_TAINTED_HIGH_RISK",
                reason=(
                    f"Blocked high-risk tool {tool_spec.name!r} while run is tainted "
                    "by untrusted external data."
                ),
                risk_level=tool_spec.risk_level.value,
            )

        # 6. Escalate MEDIUM-risk tools to human approval when tainted
        if taint_state and tool_spec.risk_level == RiskLevel.MEDIUM:
            return PolicyDecision(
                action=PolicyAction.REQUIRE_APPROVAL,
                rule_id="REQUIRE_APPROVAL_TAINTED_MEDIUM",
                reason=(
                    f"Tool {tool_spec.name!r} (MEDIUM risk) requires human approval "
                    "because run is tainted by untrusted external data."
                ),
                risk_level=tool_spec.risk_level.value,
            )

        # 7. Clean run: respect explicit requires_approval
        if tool_spec.requires_approval:
            return PolicyDecision(
                action=PolicyAction.REQUIRE_APPROVAL,
                rule_id="REQUIRE_APPROVAL_HIGH_RISK",
                reason=f"Tool {tool_spec.name!r} requires human approval.",
                risk_level=tool_spec.risk_level.value,
            )

        return PolicyDecision(
            action=PolicyAction.ALLOW,
            rule_id="ALLOW_SAFE",
            risk_level=tool_spec.risk_level.value,
        )
