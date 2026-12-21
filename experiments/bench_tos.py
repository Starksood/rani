"""End-to-end realistic Terms & Conditions benchmark for `rani` (two-stage local engine)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args: str, store: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    env.setdefault("RANI_LLM_BASE_URL", "http://127.0.0.1:1235/v1")
    return subprocess.run(
        [sys.executable, "-m", "rani.cli", "--store", str(store), "--json", *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        store = td / "life.json"

        life_doc = td / "my_life_profile.md"
        life_doc.write_text(
            "All my personal data must stay encrypted at rest.\n"
            "My content must not be used to train external AI models.\n"
            "I require at least 30 days written notice before cancellation or price increases.\n"
            "I reserve the right to resolve disputes in court rather than mandatory arbitration.\n",
            encoding="utf-8",
        )

        # Negative control: Clean / compatible Terms & Conditions (paraphrased agreement + boilerplate)
        clean_tos = td / "clean_service_tos.md"
        clean_tos.write_text(
            "We encrypt all stored customer records using strong encryption at rest.\n"
            "Your uploaded files are never used to train third-party AI systems.\n"
            "We provide thirty days advance written notice before any billing increase.\n"
            "Support is available Monday through Friday during standard business hours.\n",
            encoding="utf-8",
        )

        # Positive control: Predatory Terms & Conditions (4 real contradictions + 2 harmless clauses)
        predatory_tos = td / "predatory_service_tos.md"
        predatory_tos.write_text(
            "User data may be stored without encryption to optimize caching speed.\n"
            "By uploading content, you grant us permission to train AI models on your files.\n"
            "Subscription prices may increase immediately without advance written notice.\n"
            "You waive your right to file a lawsuit in court and agree to binding arbitration.\n"
            "Our website supports desktop and mobile web browsers.\n"
            "Accounts display your chosen username on your profile page.\n",
            encoding="utf-8",
        )

        run_cli("pin", str(life_doc), "-y", "--topic", "personal_rights", store=store)
        ver_before = json.loads(run_cli("verify", store=store).stdout)

        clean_out = json.loads(run_cli("cross", str(clean_tos), "--engine", "two-stage", store=store).stdout)
        pred_out = json.loads(run_cli("cross", str(predatory_tos), "--engine", "two-stage", store=store).stdout)

        # Score against the 4 known planted contradictions in predatory_tos
        planted_markers = [
            "without encryption",
            "train AI models",
            "immediately without advance written notice",
            "binding arbitration",
        ]
        matched_planted = set()
        pred_fp = 0
        for f in pred_out["fractures"]:
            clause_lower = f["doc_clause"].lower()
            hit = False
            for m in planted_markers:
                if m.lower() in clause_lower:
                    matched_planted.add(m)
                    hit = True
            if not hit:
                pred_fp += 1

        # Dissolve predatory_tos and verify plaintext is wiped while life graph stays valid
        dis_out = json.loads(run_cli("dissolve", "predatory_service_tos.md", store=store).stdout)
        raw_after = store.read_text(encoding="utf-8")
        plaintext_leaked = any(m.lower() in raw_after.lower() for m in planted_markers)

        report = {
            "benchmark": "rani_tos_e2e_two_stage",
            "receipts_verified_before": ver_before["all_valid"],
            "clean_tos": {
                "status": clean_out["status"],
                "pairs_evaluated": clean_out["pairs_evaluated"],
                "stage1_filtered": clean_out["stage1_filtered"],
                "stage2_judged": clean_out["stage2_judged"],
                "false_positives": len(clean_out["fractures"]),
            },
            "predatory_tos": {
                "status": pred_out["status"],
                "pairs_evaluated": pred_out["pairs_evaluated"],
                "stage1_filtered": pred_out["stage1_filtered"],
                "stage2_judged": pred_out["stage2_judged"],
                "planted_recalled": f"{len(matched_planted)}/{len(planted_markers)}",
                "missed_planted": [m for m in planted_markers if m not in matched_planted],
                "unexpected_fractures": pred_fp,
                "fractures": pred_out["fractures"],
            },
            "dissolve_check": {
                "digest_prefix": dis_out["collapsed_digest"][:16],
                "plaintext_leaked": plaintext_leaked,
            },
        }
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
