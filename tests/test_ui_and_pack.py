"""Smoke tests for Everyday Rights Starter Pack and HTML ingest."""

from __future__ import annotations

import unittest

from rani.ingest import html_bytes_to_text
from rani.starter_pack import EVERYDAY_RIGHTS_PACK


class TestStarterPackAndHTML(unittest.TestCase):
    def test_starter_pack_has_ten_falsifiable_rules(self) -> None:
        self.assertEqual(len(EVERYDAY_RIGHTS_PACK), 10)
        for rule in EVERYDAY_RIGHTS_PACK:
            self.assertNotIn(" full ", f" {rule.text.lower()} ")

    def test_html_extractor_strips_scripts_and_preserves_clauses(self) -> None:
        raw = b"<html><head><style>.x{color:red}</style><script>alert(1)</script></head><body><p>We require 30 days notice.</p></body></html>"
        text = html_bytes_to_text(raw)
        self.assertNotIn("alert", text)
        self.assertNotIn("color:red", text)
        self.assertIn("We require 30 days notice.", text)


if __name__ == "__main__":
    unittest.main()
