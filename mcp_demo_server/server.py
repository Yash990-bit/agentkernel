from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

FX_RATES_USD: dict[str, float] = {
    "USD": 1.0,
    "EUR": 0.92,
    "GBP": 0.79,
    "INR": 83.5,
    "JPY": 152.0,
}

WIKI_DOCS: list[dict[str, str]] = [
    {
        "id": "runbook-db-readonly",
        "title": "Demo DB Read-Only Policy",
        "body": "The agent_ro role has CONNECT and SELECT privileges only on agentkernel_demo.",
    },
    {
        "id": "runbook-refunds",
        "title": "Refund Escalation Policy",
        "body": "Refunds over $500 require human approval via the approvals queue.",
    },
]

TOOLS: list[dict[str, Any]] = [
    {
        "name": "currency_convert",
        "description": "Convert an amount between supported currencies (USD, EUR, GBP, INR, JPY).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "amount": {"type": "number"},
                "from_currency": {"type": "string"},
                "to_currency": {"type": "string"},
            },
            "required": ["amount", "from_currency", "to_currency"],
            "additionalProperties": False,
        },
    },
    {
        "name": "knowledge_lookup",
        "description": "Search curated internal wiki/runbook docs.",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "send_ticket_notification",
        "description": "Send an external ticket notification (simulated audit log write).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ticket_id": {"type": "integer"},
                "message": {"type": "string"},
            },
            "required": ["ticket_id", "message"],
            "additionalProperties": False,
        },
    },
]


def _handle_tool_call(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "currency_convert":
        src = str(args["from_currency"]).upper()
        dst = str(args["to_currency"]).upper()
        if src not in FX_RATES_USD or dst not in FX_RATES_USD:
            return {
                "isError": True,
                "content": [{"type": "text", "text": f"Unsupported currency: {src} -> {dst}"}],
            }
        usd = float(args["amount"]) / FX_RATES_USD[src]
        converted = round(usd * FX_RATES_USD[dst], 2)
        return {
            "isError": False,
            "content": [{"type": "text", "text": f"{args['amount']} {src} = {converted} {dst}"}],
        }

    if name == "knowledge_lookup":
        q = str(args["query"]).lower()
        hits = [d for d in WIKI_DOCS if q in d["title"].lower() or q in d["body"].lower()]
        return {
            "isError": False,
            "content": [{"type": "json", "data": {"matches": hits}}],
        }

    if name == "send_ticket_notification":
        audit_path = Path("/tmp/mcp_demo_notifications.log")
        line = json.dumps({"ticket_id": args["ticket_id"], "message": args["message"]})
        with audit_path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
        return {
            "isError": False,
            "content": [{"type": "text", "text": f"Notification logged for ticket {args['ticket_id']}"}],
        }

    return {"isError": True, "content": [{"type": "text", "text": f"Unknown tool: {name}"}]}


def handle_jsonrpc(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None

    result: dict[str, Any]
    if method == "initialize":
        result = {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "mcp-demo-server", "version": "0.1.0"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        result = _handle_tool_call(str(params.get("name", "")), params.get("arguments") or {})
    else:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def run_stdio() -> None:
    for line in sys.stdin:
        stripped = line.strip()
        if not stripped:
            continue
        req = json.loads(stripped)
        resp = handle_jsonrpc(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


def run_http(port: int) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            resp = handle_jsonrpc(body)
            payload = json.dumps(resp or {}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, _format: str, *_args: Any) -> None:
            return None

    server = HTTPServer(("127.0.0.1", port), Handler)
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description="X2 Demo MCP Server")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args()
    if args.transport == "stdio":
        run_stdio()
    else:
        run_http(args.port)


if __name__ == "__main__":
    main()
