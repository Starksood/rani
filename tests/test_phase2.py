"""Phase 2 edge-case & live HTTP E2E tests for ClauseGate, Paradox Atlas, UI server, and Rani Guard."""

from __future__ import annotations

from http.server import HTTPServer
import json
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from rani.atlas import default_verified_edges, write_atlas_json
from rani.clausegate import (
    badge_payload,
    emit_badge_json,
    format_annotations,
    format_markdown,
    git_changed_files,
    run_clausegate,
)
from rani.ui import make_handler

ROOT = Path(__file__).resolve().parents[1]


class TestPhase2EdgeCases(unittest.TestCase):
    def test_clausegate_annotations_collapsible_and_badge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            rules = td / "rules.md"
            rules.write_text("- Users may resolve disputes in court rather than mandatory arbitration.\n", encoding="utf-8")
            doc = td / "policy.md"
            doc.write_text("All disputes are resolved by mandatory binding arbitration.\n", encoding="utf-8")

            res = run_clausegate(rules, [doc], engine="lexical", threshold=0.45)
            self.assertEqual(res.status, "VIOLATIONS_FOUND")
            anns = format_annotations(res)
            self.assertEqual(len(anns), len(res.findings))
            self.assertTrue(anns[0].startswith("::error file=policy.md,line=1,title=Rani ClauseGate::"))

            md = format_markdown(res)
            self.assertIn("<!-- rani-clausegate-sticky -->", md)
            self.assertIn("<details>", md)
            self.assertIn("```diff", md)

            bp = badge_payload(res)
            self.assertEqual(bp["schemaVersion"], 1)
            self.assertEqual(bp["color"], "red")
            badge_file = emit_badge_json(res, td / "badge.json")
            self.assertEqual(json.loads(badge_file.read_text())["label"], "ClauseGate")

    def test_clausegate_unicode_and_empty_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            rules = td / "rules.md"
            rules.write_text("- We do not sell personal data or données personnelles.\n", encoding="utf-8")
            empty = td / "empty.md"
            empty.write_text("", encoding="utf-8")
            res = run_clausegate(rules, [empty], engine="lexical")
            self.assertEqual(res.status, "EQUILIBRIUM")
            self.assertEqual(res.files_checked, 1)
            self.assertEqual(badge_payload(res)["color"], "brightgreen")

    def test_git_changed_files_edge_case(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            subprocess.run(["git", "-C", str(td), "init", "-b", "main"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(td), "config", "user.email", "t@example.com"], check=True)
            subprocess.run(["git", "-C", str(td), "config", "user.name", "Test"], check=True)
            a = td / "a.md"
            a.write_text("First version of policy.\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(td), "add", "."], check=True)
            subprocess.run(["git", "-C", str(td), "commit", "-m", "c1"], check=True, capture_output=True)

            b = td / "b.md"
            b.write_text("Second new policy file.\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(td), "add", "."], check=True)
            subprocess.run(["git", "-C", str(td), "commit", "-m", "c2"], check=True, capture_output=True)

            changed = git_changed_files("HEAD~1", repo_dir=td)
            self.assertEqual([p.name for p in changed], ["b.md"])

    def test_paradox_atlas_generator(self) -> None:
        edges = default_verified_edges()
        self.assertGreaterEqual(len(edges), 8)
        self.assertEqual(len({(e.source, e.rule) for e in edges}), len(edges))
        with tempfile.TemporaryDirectory() as tmp:
            out = write_atlas_json(Path(tmp) / "atlas.json")
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["edge_count"], len(edges))
            self.assertIn("Arbitration", data["subjects"])

    def test_extension_icons_and_manifest(self) -> None:
        ext_dir = ROOT / "extensions" / "rani-guard"
        manifest = json.loads((ext_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["manifest_version"], 3)
        for size, rel in manifest["icons"].items():
            icon = ext_dir / rel
            self.assertTrue(icon.exists(), f"missing icon {size}: {icon}")
            self.assertTrue(icon.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_local_ui_http_cors_cross_and_dissolve(self) -> None:
        server = HTTPServer(("127.0.0.1", 0), make_handler("lexical"))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"
            # 1. OPTIONS CORS preflight
            req_opt = urllib.request.Request(f"{base}/api/cross", method="OPTIONS")
            with urllib.request.urlopen(req_opt, timeout=5) as resp:
                self.assertEqual(resp.status, 204)
                self.assertEqual(resp.headers.get("Access-Control-Allow-Origin"), "*")

            # 2. GET /api/starter
            with urllib.request.urlopen(f"{base}/api/starter", timeout=5) as resp:
                starter = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(len(starter["rules"]), 10)

            # 3. POST /api/cross
            payload = {
                "rules": ["I reserve the right to resolve legal disputes in court."],
                "filename": "tos.txt",
                "text": "All disputes are resolved by mandatory binding arbitration.",
            }
            req_cross = urllib.request.Request(
                f"{base}/api/cross",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_cross, timeout=5) as resp:
                cross = json.loads(resp.read().decode("utf-8"))
                self.assertGreaterEqual(len(cross["fractures"]), 1)
                sid = cross["session_id"]

            # 4. POST /api/dissolve succeeds once, then 404 on repeat
            req_dis = urllib.request.Request(
                f"{base}/api/dissolve",
                data=json.dumps({"session_id": sid}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_dis, timeout=5) as resp:
                dis = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(dis["dissolved"])
                self.assertEqual(len(dis["collapsed_digest"]), 64)

            req_dis2 = urllib.request.Request(
                f"{base}/api/dissolve",
                data=json.dumps({"session_id": sid}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req_dis2, timeout=5)
            self.assertEqual(ctx.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
