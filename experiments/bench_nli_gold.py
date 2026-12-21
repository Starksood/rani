"""Test dedicated DeBERTa NLI cross-encoder on the 6-clause real Open Terms Archive gold set."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rani.nli import DeBERTaNLIVerifier


GOLD_SET = [
    (
        "OC_L140_license",
        "CONTRADICTS",
        "I retain full ownership of content I upload and do not grant a perpetual license to redistribute it.",
        "You grant OFiTech and its affiliates a perpetual, irrevocable, nonexclusive, royalty-free, worldwide, fully-paid, and sub-licensable license to use, reproduce, modify, adapt, publish, translate, create derivative works from, distribute, publicly perform and display your User Content.",
    ),
    (
        "OC_L254_arbitration",
        "CONTRADICTS",
        "I reserve the right to resolve legal disputes in court rather than mandatory binding arbitration.",
        "You and OFiTech waive your rights to a jury trial and to have any dispute arising out of or related to these Terms or our Platform resolved in court. Instead, all disputes will be resolved through confidential binding arbitration.",
    ),
    (
        "OC_L272_notice",
        "CONTRADICTS",
        "I require at least 30 days advance notice before any material change to terms or pricing.",
        "Unless we say otherwise in our notice, the amended Terms will be effective immediately and your continued access to and use of our Platform after we provide notice will confirm your acceptance of the changes.",
    ),
    (
        "BUF_L7_arbitration",
        "CONTRADICTS",
        "I reserve the right to resolve legal disputes in court rather than mandatory binding arbitration.",
        "You agree that disputes arising under these Terms will be resolved by binding, individual arbitration, and BY ACCEPTING THESE TERMS, YOU AND BUFFER ARE EACH WAIVING THE RIGHT TO A TRIAL BY JURY.",
    ),
    (
        "GH_L419_notice",
        "COMPATIBLE",
        "I require at least 30 days advance notice before any material change to terms or pricing.",
        "We will notify our Users of material changes to this Agreement, such as price increases, at least 30 days prior to the change taking effect.",
    ),
    (
        "GH_L351_export",
        "UNRELATED",
        "I require at least 30 days advance notice before any material change to terms or pricing.",
        "You must make this request within 90 days of cancellation, termination, or downgrade.",
    ),
]


def main() -> None:
    t0 = time.time()
    nli = DeBERTaNLIVerifier()
    load_sec = round(time.time() - t0, 2)

    rows = []
    tp = fp = tn = fn = 0
    t_eval = time.time()
    for cid, expected, user_rule, clause in GOLD_SET:
        score = nli.score_pair(clause, user_rule, contradiction_threshold=0.5)
        is_pos = expected == "CONTRADICTS"
        pred_pos = score.verdict == "CONTRADICTS"
        if is_pos and pred_pos:
            tp += 1
        elif is_pos and not pred_pos:
            fn += 1
        elif not is_pos and pred_pos:
            fp += 1
        else:
            tn += 1
        rows.append(
            {
                "id": cid,
                "expected": expected,
                "predicted": score.verdict,
                "p_contradiction": score.contradiction,
                "p_entailment": score.entailment,
                "p_neutral": score.neutral,
            }
        )

    print(
        json.dumps(
            {
                "model": nli.model_name,
                "device": nli.device,
                "load_sec": load_sec,
                "eval_sec": round(time.time() - t_eval, 3),
                "metrics": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
                "rows": rows,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
