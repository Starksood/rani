"""Full 3-document Open Terms Archive benchmark using nomic-embed (Stage 1) + DeBERTa NLI (Stage 2).

Fixes the earlier `<= 500` char drop bug by splitting long table cells/paragraphs
cleanly into sentences/segments while preserving original line numbers & SHA-256.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rani.ingest import file_sha256
from rani.nli import DeBERTaNLIVerifier
from rani.semantic import EmbeddingClient, cosine_similarity
from rani.store import _salted_digest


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

_HTML_BR_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_SENT_RE = re.compile(r"(?<=[.!?])\s+")


def extract_legal_chunks(path: Path) -> list[dict]:
    raw = path.read_bytes()
    sha = file_sha256(path)
    text = raw.decode("utf-8", errors="replace")
    chunks = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        cleaned_line = _HTML_BR_RE.sub("\n", line)
        # Split markdown table rows by `|` so both columns become searchable clauses
        segments = cleaned_line.split("|") if line.strip().startswith("|") else [cleaned_line]
        for seg in segments:
            for sub in seg.splitlines():
                s = sub.strip().lstrip("#*-• ").replace("**", "").strip()
                if len(s) < 40 or s.startswith("http") or s.startswith("["):
                    continue
                if len(s) > 450:
                    for sent in _SENT_RE.split(s):
                        st = sent.strip()
                        if 40 <= len(st) <= 450:
                            chunks.append({"line": line_no, "text": st, "sha256": sha})
                else:
                    chunks.append({"line": line_no, "text": s, "sha256": sha})
    # Deduplicate identical text while preserving earliest line number
    seen = set()
    unique = []
    for ch in chunks:
        key = " ".join(ch["text"].lower().split())
        if key in seen:
            continue
        seen.add(key)
        unique.append(ch)
    return unique


def main() -> None:
    base_url = os.environ.get("RANI_LLM_BASE_URL", "http://127.0.0.1:1235/v1")
    embed = EmbeddingClient(base_url=base_url)
    nli = DeBERTaNLIVerifier()

    fact_vecs = [embed.embed(f) for f in LIFE_FACTS]
    max_topic_dist = 0.40
    top_k_per_fact = 8
    con_threshold = 0.65

    results = []
    for fname in TARGET_DOCS:
        t0 = time.time()
        fpath = REAL_DATA / fname
        clauses = extract_legal_chunks(fpath)
        clause_vecs = [embed.embed(c["text"]) for c in clauses]

        pairs_total = len(LIFE_FACTS) * len(clauses)
        stage1_passed = 0
        fractures = []

        for fi, (ftext, fvec) in enumerate(zip(LIFE_FACTS, fact_vecs)):
            scored = []
            for c, cvec in zip(clauses, clause_vecs):
                dist = round(max(0.0, min(1.0, 1.0 - cosine_similarity(fvec, cvec))), 6)
                if dist <= max_topic_dist:
                    scored.append((dist, c))
            scored.sort(key=lambda row: row[0])
            shortlist = scored[:top_k_per_fact]
            stage1_passed += len(shortlist)

            for dist, c in shortlist:
                sc = nli.score_pair(c["text"], ftext, contradiction_threshold=con_threshold)
                if sc.verdict == "CONTRADICTS":
                    receipt = _salted_digest(
                        {"doc": fname, "sha256": c["sha256"], "line": c["line"], "fact_idx": fi}
                    )
                    fractures.append(
                        {
                            "fact": ftext,
                            "doc_line": c["line"],
                            "raw_cosine": dist,
                            "p_contradiction": sc.contradiction,
                            "doc_clause": c["text"],
                            "receipt_prefix": receipt[:16],
                        }
                    )

        fractures.sort(key=lambda r: -r["p_contradiction"])
        results.append(
            {
                "document": fname,
                "unique_clauses": len(clauses),
                "pairs_total": pairs_total,
                "stage1_passed": stage1_passed,
                "stage1_filtered_pct": round(100.0 * (1.0 - stage1_passed / max(1, pairs_total)), 2),
                "fractures_found": len(fractures),
                "elapsed_sec": round(time.time() - t0, 2),
                "top_fractures": fractures[:6],
            }
        )

    print(
        json.dumps(
            {
                "benchmark": "real_world_open_terms_archive_nli",
                "stage1_model": embed.model,
                "stage2_model": nli.model_name,
                "device": nli.device,
                "contradiction_threshold": con_threshold,
                "results": results,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
