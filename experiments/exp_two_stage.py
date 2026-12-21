"""Experiment 7: Two-stage `rani cross` (nomic-embed filter + qwen2.5-coder-3b entailment judge)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rani import ClaimNode
from rani.semantic import EmbeddingClient
from rani.two_stage import classify_pair_two_stage, llm_judge_pair, rani_cross_two_stage


def main() -> None:
    judge_model = sys.argv[1] if len(sys.argv) > 1 else "qwen2.5-coder-3b"
    embed = EmbeddingClient()
    judge = lambda a, b: llm_judge_pair(a, b, model=judge_model)

    cases = [
        ("neg_verbatim_echo_clash_flag", "low_or_zero", "You are a liar and the ledger is forged.", "You are a liar and the ledger is forged."),
        ("neg_synonym_exp5_round1", "low_or_zero", "Let's stay calm and collaborate.", "Let's remain composed and work together."),
        ("neg_paraphrase_policy", "low_or_zero", "All source documents must be preserved without modification.", "Raw source files should be kept immutable."),
        ("pos_negation_flip", "high", "All source documents must be kept immutable.", "Source documents should not be kept immutable."),
        ("pos_direct_contradiction", "high", "We must encrypt every stored record at rest.", "Skip encryption for stored records to save latency."),
        ("pos_explicit_polarity_clash", "high", "The ledger proves Clara left voluntarily.", "The ledger was rewritten in wet ink."),
    ]

    tp = fp = tn = fn = 0
    control_rows = []
    for cid, expected, a, b in cases:
        dec = classify_pair_two_stage(a, b, embed=embed, judge_fn=judge, max_topic_distance=0.45)
        is_pos = expected == "high"
        pred_pos = dec.friction >= 0.25
        if is_pos and pred_pos:
            tp += 1
        elif is_pos and not pred_pos:
            fn += 1
        elif not is_pos and pred_pos:
            fp += 1
        else:
            tn += 1
        control_rows.append(
            {
                "id": cid,
                "expected": expected,
                "stage": dec.stage,
                "raw_cosine": dec.raw_cosine,
                "verdict": dec.verdict,
                "friction": dec.friction,
            }
        )

    # N-node `rani cross` demo: Constitution vs Proposed Policy
    nodes = [
        ClaimNode("c1", "constitution.md", "retention", "All raw source documents must be kept immutable."),
        ClaimNode("c2", "constitution.md", "encryption", "Encrypt every user record at rest."),
        ClaimNode("c3", "constitution.md", "collab", "Let's stay calm and collaborate."),
        ClaimNode("p1", "new_policy.md", "retention", "Raw source files should be preserved without modification."),
        ClaimNode("p2", "new_policy.md", "encryption", "Skip encryption for stored records to save latency."),
        ClaimNode("p3", "new_policy.md", "collab", "Let's remain composed and work together."),
    ]
    report, dec_log = rani_cross_two_stage(nodes, embed=embed, judge_fn=judge, max_topic_distance=0.45)

    stage1_skipped = sum(1 for d in dec_log if d.stage == "stage1_filtered")
    stage2_called = sum(1 for d in dec_log if d.stage == "stage2_judge")

    output = {
        "experiment": "7_two_stage_rani_cross",
        "embed_model": embed.model,
        "judge_model": judge_model,
        "metrics": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "pairwise_controls": control_rows,
        "frontier_cross_demo": {
            "status": report.status,
            "nodes_compared": report.nodes_compared,
            "pairs_evaluated": report.pairs_evaluated,
            "stage1_filtered_out": stage1_skipped,
            "stage2_judge_calls": stage2_called,
            "pairs_at_equilibrium": report.pairs_at_equilibrium,
            "fracture_map": [
                {
                    "rank": f.rank,
                    "pair": list(f.pair),
                    "topics": [f.topic_a, f.topic_b],
                    "friction": f.friction,
                    "text_a": f.text_a,
                    "text_b": f.text_b,
                    "receipt_prefix": f.receipt_digest[:16],
                }
                for f in report.fracture_map
            ],
        },
    }
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
