"""Rigorous tests for ClauseGate (CI policy & promise gate)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rani.clausegate import format_markdown, load_rules, run_clausegate

ROOT = Path(__file__).resolve().parents[1]


class TestClauseGate(unittest.TestCase):
    def test_equilibrium_on_compatible_policy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            rules = td / "rules.md"
            rules.write_text("# Pinned Promises\n- All customer data must be encrypted at rest.\n", encoding="utf-8")
            doc = td / "security.md"
            doc.write_text("All customer data is encrypted at rest using AES-256.\n", encoding="utf-8")

            res = run_clausegate(rules, [doc], engine="lexical")
            self.assertEqual(res.status, "EQUILIBRIUM")
            self.assertEqual(res.findings, [])
            self.assertIn("EQUILIBRIUM", format_markdown(res))

    def test_detects_violation_with_receipt_and_cli_exit_code_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            rules = td / "rules.md"
            rules.write_text(
                "- Customer records must not be stored without encryption.\n"
                "- Users may resolve disputes in court rather than mandatory arbitration.\n",
                encoding="utf-8",
            )
            doc = td / "new_policy.md"
            doc.write_text(
                "All disputes are resolved by mandatory binding arbitration.\n"
                "Our support desk is open weekdays.\n",
                encoding="utf-8",
            )

            res = run_clausegate(rules, [doc], engine="lexical", threshold=0.45)
            self.assertEqual(res.status, "VIOLATIONS_FOUND")
            self.assertGreaterEqual(len(res.findings), 1)
            self.assertEqual(len(res.findings[0].receipt), 16)
            self.assertIn("mandatory binding arbitration", res.findings[0].clause)
            md = format_markdown(res)
            self.assertIn("promise collision(s) found", md)

            env = dict(os.environ)
            env["PYTHONPATH"] = str(ROOT / "src")
            proc = subprocess.run(
                [sys.executable, "-m", "rani.cli", "--json", "gate", str(doc), "--rules", str(rules), "--threshold", "0.45", "--fail-on-violation"],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(proc.returncode, 2)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["status"], "VIOLATIONS_FOUND")

    def test_missing_rules_file_fails_loudly(self) -> None:
        with self.assertRaises(FileNotFoundError):
            load_rules("/tmp/does_not_exist_rani_rules_xyz.md")

    def test_empty_rules_file_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            rules = td / "empty.md"
            rules.write_text("# Just a heading\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                run_clausegate(rules, [], engine="lexical")


if __name__ == "__main__":
    unittest.main()
