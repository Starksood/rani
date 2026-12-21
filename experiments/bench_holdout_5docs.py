"""Blind holdout benchmark across the 5 untouched real Open Terms Archive documents.

Zero overlap with the 3 ToS documents used during tuning. Uses the full 10-rule
Everyday Rights Starter Pack, `nomic-embed` Stage 1, and bidirectional DeBERTa NLI Stage 2.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from experiments.bench_real_world_nli import extract_legal_chunks, REAL_DATA
from rani.nli import DeBERTaNLIVerifier
from rani.semantic import EmbeddingClient, cosine_similarity
from rani.starter_pack import EVERYDAY_RIGHTS_PACK


HOLDOUT_DOCS = [
    "github_privacy_policy.md",
    "buffer_privacy_policy.md",
    "brevo_privacy_policy.md",
    "open_collective_privacy_policy.md",
    "buffer_developer_terms.md",
]


def main() -> None:
    base_url = os.environ.get("RANI_LLM_BASE_URL", "http://127.0.0.1:1235/v1")
    embed = EmbeddingClient(base_url=base_url)
    nli = DeBERTaNLIVerifier()

    rules = [r.text for r in EVERYDAY_RIGHTS_PACK]
    rule_vecs = [embed.embed(r) for r in rules]

    max_topic_dist = 0.36
    top_k_per_rule = 5
    min_bidir_threshold = 0.65

    total_pairs = 0
    total_stage1_passed = 0
    total_flagged = 0
    doc_reports = []
    t_all = time.time()

    for fname in HOLDOUT_DOCS:
        t0 = time.time()
        fpath = REAL_DATA / fname
        clauses = extract_legal_chunks(fpath)
        clause_vecs = [embed.embed(c["text"]) for c in clauses]

        pairs = len(rules) * len(clauses)
        total_pairs += pairs
        s1_pass = 0
        hits = []

        for ri, (rtext, rvec) in enumerate(zip(rules, rule_vecs)):
            scored = []
            for c, cvec in zip(clauses, clause_vecs):
                dist = 1.0 - cosine_similarity(rvec, cvec)
                if dist <= max_topic_dist:
                    scored.append((dist, c))
            scored.sort(key=lambda row: row[0])
            shortlist = scored[:top_k_per_rule]
            s1_pass += len(shortlist)

            for dist, c in shortlist:
                sc = nli.score_bidirectional(c["text"], rtext, min_threshold=min_bidir_threshold)
                if sc.verdict == "CONTRADICTS":
                    hits.append(
                        {
                            "rule_id": EVERYDAY_RIGHTS_PACK[ri].rule_id,
                            "line": c["line"],
                            "p_min": sc.min_contradiction,
                            "raw_cosine": round(dist, 4),
                            "clause": c["text"][:220],
                        }
                    )

        total_stage1_passed += s1_pass
        hits.sort(key=lambda h: -h["p_min"])
        total_flagged += len(hits)
        doc_reports.append(
            {
                "document": fname,
                "unique_clauses": len(clauses),
                "pairs_total": pairs,
                "stage1_passed": s1_pass,
                "stage1_filtered_pct": round(100.0 * (1.0 - s1_pass / max(1, pairs)), 2),
                "flagged": len(hits),
                "elapsed_sec": round(time.time() - t0, 2),
                "top_hits": hits[:3],
            }
        )

    print(
        json.dumps(
            {
                "benchmark": "holdout_5docs_10rules_blind",
                "docs": len(HOLDOUT_DOCS),
                "total_pairs": total_pairs,
                "total_stage1_passed": total_stage1_passed,
                "overall_stage1_filtered_pct": round(100.0 * (1.0 - total_stage1_passed / max(1, total_pairs)), 2),
                "total_flagged": total_flagged,
                "total_elapsed_sec": round(time.time() - t_all, 2),
                "reports": doc_reports,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
