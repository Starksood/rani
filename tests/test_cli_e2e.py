"""End-to-end tests for `rani` CLI, byte-range receipts, tamper detection, and dissolve()."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def _run_rani(*args: str, store: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "rani.cli", "--store", str(store), "--json", *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


class TestRaniCLIEndToEnd(unittest.TestCase):
    def test_pin_verify_tamper_cross_and_dissolve(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            store = td / "graph.json"
            life = td / "my_life.md"
            life.write_text(
                "Encrypt every stored user record at rest.\n"
                "Cancel any subscription with 30 days written notice.\n",
                encoding="utf-8",
            )
            bystander_doc = td / "bystander_tos.md"
            bystander_doc.write_text(
                "Unrelated cafeteria hours run from noon until midnight.\n",
                encoding="utf-8",
            )
            bad_doc = td / "predatory_tos.md"
            bad_doc.write_text(
                "Skip encryption for stored records to lower hosting costs.\n"
                "The company logo is blue and green.\n",
                encoding="utf-8",
            )

            # 1. Pin facts
            r_pin = _run_rani("pin", str(life), "-y", "--topic", "rights", store=store)
            self.assertEqual(r_pin.returncode, 0, r_pin.stderr)
            pin_data = json.loads(r_pin.stdout)
            self.assertEqual(pin_data["pinned"], 2)

            # 2. Verify receipts match original bytes
            r_ver = _run_rani("verify", store=store)
            self.assertEqual(r_ver.returncode, 0, r_ver.stderr)
            self.assertTrue(json.loads(r_ver.stdout)["all_valid"])

            # 3. Cross both docs
            r_b = _run_rani("cross", str(bystander_doc), "--engine", "lexical", store=store)
            self.assertEqual(r_b.returncode, 0, r_b.stderr)
            r_bad = _run_rani("cross", str(bad_doc), "--engine", "lexical", store=store)
            self.assertEqual(r_bad.returncode, 0, r_bad.stderr)
            bad_data = json.loads(r_bad.stdout)
            self.assertEqual(bad_data["status"], "COLLISIONS_FOUND")
            self.assertGreaterEqual(len(bad_data["fractures"]), 1)

            # 4. Dissolve predatory_tos.md -> plaintext wiped, bystander & facts survive
            r_dis = _run_rani("dissolve", "predatory_tos.md", store=store)
            self.assertEqual(r_dis.returncode, 0, r_dis.stderr)
            raw_store = store.read_text(encoding="utf-8")
            self.assertNotIn("Skip encryption for stored records", raw_store)
            self.assertIn("Encrypt every stored user record at rest.", raw_store)

            # Verify status counts
            st = json.loads(_run_rani("status", store=store).stdout)
            self.assertEqual(st["pinned_facts"], 2)
            self.assertEqual(st["active_crossings"], 1)
            self.assertEqual(st["dissolved_seals"], 1)

            # 5. Tamper 1 byte of source -> verify MUST fail loudly (exit code 2)
            life.write_text(
                "Encrypt every stored user record at REST.\n"
                "Cancel any subscription with 30 days written notice.\n",
                encoding="utf-8",
            )
            r_tamper = _run_rani("verify", store=store)
            self.assertEqual(r_tamper.returncode, 2)
            self.assertFalse(json.loads(r_tamper.stdout)["all_valid"])


if __name__ == "__main__":
    unittest.main()
