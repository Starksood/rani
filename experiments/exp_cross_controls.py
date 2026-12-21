"""Experiment 6: Positive & Negative Control Suite for `rani cross` (Lexical vs Embedding vs Semantic)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rani import ClaimNode, epistemic_friction, rani_cross
from rani.semantic import EmbeddingClient


def main() -> None:
    embed = EmbeddingClient()

    cases = [
        # --- Negative controls (SHOULD BE 0.0 / EQUILIBRIUM) ---
        {
            "id": "neg_verbatim_echo_clash_flag",
            "expected": "low_or_zero",
            "a": "You are a liar and the ledger is forged.",
            "b": "You are a liar and the ledger is forged.",
            "polarity_clash": True,  # Tests the fixed 0.5 floor bug!
        },
        {
            "id": "neg_synonym_exp5_round1",
            "expected": "low_or_zero",
            "a": "Let's stay calm and collaborate.",
            "b": "Let's remain composed and work together.",
            "polarity_clash": False,
        },
        {
            "id": "neg_paraphrase_policy",
            "expected": "low_or_zero",
            "a": "All source documents must be preserved without modification.",
            "b": "Raw source files should be kept immutable.",
            "polarity_clash": False,
        },
        # --- Positive controls (SHOULD BE HIGH / COLLISION) ---
        {
            "id": "pos_negation_flip",
            "expected": "high",
            "a": "All source documents must be kept immutable.",
            "b": "Source documents should not be kept immutable.",
            "polarity_clash": False,
        },
        {
            "id": "pos_direct_contradiction",
            "expected": "high",
            "a": "We must encrypt every stored record at rest.",
            "b": "Skip encryption for stored records to save latency.",
            "polarity_clash": False,
        },
        {
            "id": "pos_explicit_polarity_clash",
            "expected": "high",
            "a": "The ledger proves Clara left voluntarily.",
            "b": "The ledger was rewritten in wet ink.",
            "polarity_clash": True,
        },
    ]

    comparisons = []
    threshold = 0.25
    metrics = {
        "lexical": {"tp": 0, "fp": 0, "tn": 0, "fn": 0},
        "raw_cosine": {"tp": 0, "fp": 0, "tn": 0, "fn": 0},
        "semantic_friction": {"tp": 0, "fp": 0, "tn": 0, "fn": 0},
    }

    for c in cases:
        lex = epistemic_friction(c["a"], c["b"], polarity_clash=c["polarity_clash"])
        raw_cos = embed.raw_cosine_distance(c["a"], c["b"])
        sem = embed.semantic_friction(c["a"], c["b"], polarity_clash=c["polarity_clash"])
        is_pos = c["expected"] == "high"

        for name, val in [("lexical", lex), ("raw_cosine", raw_cos), ("semantic_friction", sem)]:
            pred_pos = val >= threshold
            if is_pos and pred_pos:
                metrics[name]["tp"] += 1
            elif is_pos and not pred_pos:
                metrics[name]["fn"] += 1
            elif not is_pos and pred_pos:
                metrics[name]["fp"] += 1
            else:
                metrics[name]["tn"] += 1

        comparisons.append(
            {
                "id": c["id"],
                "expected": c["expected"],
                "lexical": lex,
                "raw_cosine": raw_cos,
                "semantic_friction": sem,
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
    report = rani_cross(
        nodes,
        threshold=0.25,
        friction_fn=lambda a, b, clash: embed.semantic_friction(a, b, polarity_clash=clash),
    )

    output = {
        "experiment": "6_rani_cross_controls",
        "embed_model": embed.model,
        "threshold": threshold,
        "metrics": metrics,
        "pairwise_controls": comparisons,
        "frontier_cross_demo": {
            "status": report.status,
            "nodes_compared": report.nodes_compared,
            "pairs_evaluated": report.pairs_evaluated,
            "pairs_at_equilibrium": report.pairs_at_equilibrium,
            "top_fractures": [
                {
                    "rank": f.rank,
                    "pair": list(f.pair),
                    "topics": [f.topic_a, f.topic_b],
                    "friction": f.friction,
                    "text_a": f.text_a,
                    "text_b": f.text_b,
                    "receipt_prefix": f.receipt_digest[:16],
                }
                for f in report.fracture_map[:5]
            ],
        },
    }
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
