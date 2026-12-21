"""Protocol tests for rani's zero-dependency stdio MCP server."""

from __future__ import annotations

import json
import unittest

from rani.mcp_server import handle_request


class TestRaniMCPServer(unittest.TestCase):
    def test_initialize_and_list_tools(self) -> None:
        init = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "rani-mcp")
        listed = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        names = {t["name"] for t in listed["result"]["tools"]}
        self.assertEqual(names, {"rani_starter_rules", "rani_cross_text", "rani_verify_span"})

    def test_starter_rules_and_cross_text(self) -> None:
        r_rules = handle_request(
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "rani_starter_rules", "arguments": {}}}
        )
        rules_data = json.loads(r_rules["result"]["content"][0]["text"])
        self.assertEqual(len(rules_data["rules"]), 10)

        r_cross = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "rani_cross_text",
                    "arguments": {
                        "text": "All disputes are resolved by mandatory binding arbitration.",
                        "rules": ["I reserve the right to resolve legal disputes in court."],
                        "threshold": 0.4,
                    },
                },
            }
        )
        cross_data = json.loads(r_cross["result"]["content"][0]["text"])
        self.assertEqual(cross_data["status"], "COLLISIONS_FOUND")
        self.assertGreaterEqual(len(cross_data["fractures"]), 1)


if __name__ == "__main__":
    unittest.main()
