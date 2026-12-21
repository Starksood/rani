"""Real-world Open Terms Archive benchmark v2: Atomic user rules + Bidirectional NLI.

Compares directly against v1 (26 total flagged: github=5, buffer=14, open_collective=7).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from experiments.bench_real_world_nli import extract_legal_chunks, REAL_DATA, TARGET_DOCS
from rani.nli import DeBERTaNLIVerifier
from rani.semantic import EmbeddingClient, cosine_similarity
from rani.store import _salted_digest


# Compound rule split into atomic single-claim rules!
ATOMIC_LIFE_FACTS = [
    "I require at least 30 days advance notice before any material change to terms or pricing.",
    "I reserve the right to resolve legal disputes in court rather than mandatory binding arbitration.",
    "I retain full ownership of content I upload.",
    "I do not grant a perpetual, irrevocable license to redistribute my content.",
    "My personal data must never be sold to third parties or advertisers.",
]


def main() -> None:
    base_url = os.environ.get("RANI_LLM_BASE_URL", "http://127.0.0.1:1235/v1")
    embed = EmbeddingClient(base_url=base_url)
    nli = DeBERTaNLIVerifier()

    fact_vecs = [embed.embed(f) for f in ATOMIC_LIFE_FACTS]
    max_topic_dist = 0.36
    top_k_per_fact = 8
    min_bidir_threshold = 0.65

    results = []
    for fname in TARGET_DOCS:
        t0 = time.time()
        fpath = REAL_DATA / fname
        clauses = extract_legal_chunks(fpath)
        clause_vecs = [embed.embed(c["text"]) for c in clauses]

        pairs_total = len(ATOMIC_LIFE_FACTS) * len(clauses)
        stage1_passed = 0
        fractures = []

        for fi, (ftext, fvec) in enumerate(zip(ATOMIC_LIFE_FACTS, fact_vecs)):
            scored = []
            for c, cvec in zip(clauses, clause_vecs):
                dist = round(max(0.0, min(1.0, 1.0 - cosine_similarity(fvec, cvec))), 6)
                if dist <= max_topic_dist:
                    scored.append((dist, c))
            scored.sort(key=lambda row: row[0])
            shortlist = scored[:top_k_per_fact]
            stage1_passed += len(shortlist)

            for dist, c in shortlist:
                sc = nli.score_bidirectional(c["text"], ftext, min_threshold=min_bidir_threshold)
                if sc.verdict == "CONTRADICTS":
                    receipt = _salted_digest(
                        {"doc": fname, "sha256": c["sha256"], "line": c["line"], "fact_idx": fi}
                    )
                    fractures.append(
                        {
                            "fact": ftext,
                            "doc_line": c["line"],
                            "raw_cosine": dist,
                            "p_fwd": sc.forward.contradiction,
                            "p_bwd": sc.backward.contradiction,
                            "p_min": sc.min_contradiction,
                            "doc_clause": c["text"],
                            "receipt_prefix": receipt[:16],
                        }
                    )

        fractures.sort(key=lambda r: -r["p_min"])
        results.append(
            {
                "document": fname,
                "unique_clauses": len(clauses),
                "pairs_total": pairs_total,
                "stage1_passed": stage1_passed,
                "stage1_filtered_pct": round(100.0 * (1.0 - stage1_passed / max(1, pairs_total)), 2),
                "fractures_found": len(fractures),
                "elapsed_sec": round(time.time() - t0, 2),
                "fractures": fractures,
            }
        )

    total_flagged = sum(r["fractures_found"] for r in results)
    print(
        json.dumps(
            {
                "benchmark": "real_world_open_terms_archive_nli_v2_atomic_bidir",
                "total_flagged": total_flagged,
                "v1_total_flagged": 26,
                "min_bidir_threshold": min_bidir_threshold,
                "results": results,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
