"""Real-world Terms of Service benchmark using Open Terms Archive documents."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rani.ingest import ingest_file
from rani.semantic import EmbeddingClient, cosine_similarity
from rani.store import LifeGraphStore, _salted_digest, StoredCrossing, StoredFracture
from rani.two_stage import llm_judge_pair


REAL_DATA = ROOT / "experiments" / "real_data"

TARGET_DOCS = [
    "github_terms_of_service.md",
    "buffer_terms_of_service.md",
    "open_collective_terms_of_service.md",
]

LIFE_FACTS = [
    "I require at least 30 days advance notice before any material change to terms or pricing.",
    "I reserve the right to resolve legal disputes in court rather than mandatory binding arbitration.",
    "I retain full ownership of content I upload and do not grant a perpetual license to redistribute it.",
    "My personal data must never be sold to third parties or advertisers.",
]


def main() -> None:
    base_url = os.environ.get("RANI_LLM_BASE_URL", "http://127.0.0.1:1235/v1")
    embed = EmbeddingClient(base_url=base_url)
    judge_model = sys.argv[1] if len(sys.argv) > 1 else "qwen2.5-coder-3b"

    # Pre-embed the 4 life facts once.
    fact_vecs = [embed.embed(f) for f in LIFE_FACTS]
    max_topic_dist = 0.42
    top_k_per_fact = 6

    all_reports = []
    for fname in TARGET_DOCS:
        t0 = time.time()
        fpath = REAL_DATA / fname
        raw_clauses = ingest_file(fpath, prefix="tos")
        # Keep substantive legal prose sentences (skip tiny headers/TOC/link-only lines)
        clauses = [
            c for c in raw_clauses
            if 45 <= len(c.text) <= 500 and not c.text.startswith("http") and not c.text.startswith("[")
        ]

        # Embed unique clauses in one fast local pass (cached inside EmbeddingClient)
        clause_vecs = [embed.embed(c.text) for c in clauses]
        pairs_total = len(LIFE_FACTS) * len(clauses)
        stage1_candidates = 0
        stage2_calls = 0
        fractures = []

        for fi, (ftext, fvec) in enumerate(zip(LIFE_FACTS, fact_vecs)):
            scored = []
            for c, cvec in zip(clauses, clause_vecs):
                dist = round(max(0.0, min(1.0, 1.0 - cosine_similarity(fvec, cvec))), 6)
                if dist <= max_topic_dist:
                    scored.append((dist, c))
            scored.sort(key=lambda row: row[0])
            shortlist = scored[:top_k_per_fact]
            stage1_candidates += len(shortlist)

            for dist, c in shortlist:
                stage2_calls += 1
                verdict = llm_judge_pair(ftext, c.text, model=judge_model, base_url=base_url)
                if verdict == "CONTRADICTS":
                    friction = round(min(1.0, max(0.70, 1.0 - dist * 0.4)), 6)
                    receipt = _salted_digest(
                        {
                            "doc": fname,
                            "doc_sha256": c.source_sha256,
                            "byte_start": c.byte_start,
                            "byte_end": c.byte_end,
                            "fact_idx": fi,
                        }
                    )
                    fractures.append(
                        {
                            "fact": ftext,
                            "doc_line": c.line_number,
                            "doc_bytes": [c.byte_start, c.byte_end],
                            "raw_cosine": dist,
                            "friction": friction,
                            "doc_clause": c.text,
                            "receipt_prefix": receipt[:16],
                        }
                    )

        fractures.sort(key=lambda r: -r["friction"])
        elapsed = round(time.time() - t0, 2)
        all_reports.append(
            {
                "document": fname,
                "file_bytes": fpath.stat().st_size,
                "raw_clauses": len(raw_clauses),
                "substantive_clauses": len(clauses),
                "pairs_total": pairs_total,
                "stage1_passed": stage1_candidates,
                "stage1_filtered_pct": round(100.0 * (1.0 - (stage1_candidates / max(1, pairs_total))), 2),
                "stage2_judge_calls": stage2_calls,
                "fractures_found": len(fractures),
                "elapsed_sec": elapsed,
                "top_fractures": fractures[:5],
            }
        )

    print(json.dumps({"benchmark": "real_world_open_terms_archive", "judge_model": judge_model, "results": all_reports}, indent=2))


if __name__ == "__main__":
    main()
