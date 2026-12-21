"""rani.mcp_server — Thin zero-dependency stdio JSON-RPC MCP wrapper for Rani.

Exposes:
  - rani_starter_rules : return the 10-rule Everyday Rights Starter Pack
  - rani_cross_text    : cross document text against rules locally and return fractures
  - rani_verify_span   : re-hash a local source file and verify an exact UTF-8 byte span
"""

from __future__ import annotations

from dataclasses import asdict
import json
import sys
from typing import Any, Dict, List, Optional

from rani.ingest import split_bytes_into_clauses, verify_span
from rani.kernel import epistemic_friction
from rani.starter_pack import EVERYDAY_RIGHTS_PACK
from rani.store import _salted_digest


SERVER_INFO = {"name": "rani-mcp", "version": "0.1.0"}
PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "rani_starter_rules",
        "description": "Return Rani's 10-rule Everyday Rights Starter Pack (specific, falsifiable rules).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "rani_cross_text",
        "description": "Cross document text against a list of rules locally and return contradicting clauses with receipts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Document text (Terms & Conditions, lease, policy, etc.)."},
                "rules": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Rules to check against. Defaults to the Everyday Rights Starter Pack.",
                },
                "source_name": {"type": "string", "default": "document.txt"},
                "threshold": {"type": "number", "default": 0.72},
            },
            "required": ["text"],
            "additionalProperties": False,
        },
    },
    {
        "name": "rani_verify_span",
        "description": "Re-hash a local source file and verify an exact UTF-8 byte-range receipt.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source_path": {"type": "string"},
                "expected_sha256": {"type": "string"},
                "byte_start": {"type": "integer"},
                "byte_end": {"type": "integer"},
                "expected_text": {"type": "string"},
            },
            "required": ["source_path", "expected_sha256", "byte_start", "byte_end", "expected_text"],
            "additionalProperties": False,
        },
    },
]


def _call_tool(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    if name == "rani_starter_rules":
        payload = {"rules": [asdict(r) for r in EVERYDAY_RIGHTS_PACK]}
        return {"content": [{"type": "text", "text": json.dumps(payload, indent=2)}]}

    if name == "rani_cross_text":
        text = str(arguments.get("text") or "")
        raw_rules = arguments.get("rules")
        rules: List[str] = (
            [str(r).strip() for r in raw_rules if str(r).strip()]
            if isinstance(raw_rules, list) and raw_rules
            else [r.text for r in EVERYDAY_RIGHTS_PACK]
        )
        source_name = str(arguments.get("source_name") or "document.txt")
        threshold = float(arguments.get("threshold", 0.72))

        clauses = [c for c in split_bytes_into_clauses(text.encode("utf-8"), source_path=source_name) if len(c.text) >= 20]
        fractures = []
        pairs_checked = 0
        for rule in rules:
            for cl in clauses:
                pairs_checked += 1
                f = epistemic_friction(rule, cl.text)
                if f >= threshold:
                    receipt = _salted_digest(
                        {
                            "source": source_name,
                            "line": cl.line_number,
                            "byte_start": cl.byte_start,
                            "byte_end": cl.byte_end,
                            "rule": rule,
                        }
                    )
                    fractures.append(
                        {
                            "rule": rule,
                            "clause": cl.text,
                            "line": cl.line_number,
                            "byte_start": cl.byte_start,
                            "byte_end": cl.byte_end,
                            "friction": f,
                            "receipt": receipt[:16],
                        }
                    )
        fractures.sort(key=lambda r: -r["friction"])
        out = {
            "status": "COLLISIONS_FOUND" if fractures else "EQUILIBRIUM",
            "source": source_name,
            "pairs_checked": pairs_checked,
            "fractures": fractures[:25],
        }
        return {"content": [{"type": "text", "text": json.dumps(out, indent=2)}]}

    if name == "rani_verify_span":
        valid = verify_span(
            str(arguments["source_path"]),
            str(arguments["expected_sha256"]),
            int(arguments["byte_start"]),
            int(arguments["byte_end"]),
            str(arguments["expected_text"]),
        )
        return {"content": [{"type": "text", "text": json.dumps({"valid": valid}, indent=2)}]}

    raise ValueError(f"unknown tool: {name}")


def handle_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        try:
            result = _call_tool(str(params.get("name") or ""), dict(params.get("arguments") or {}))
            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"isError": True, "content": [{"type": "text", "text": str(exc)}]},
            }
    if req_id is None:
        return None
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
