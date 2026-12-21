"""rani.atlas — Offline Paradox Atlas generator (`docs/atlas.json`)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import List

from rani.store import _salted_digest


@dataclass(frozen=True)
class AtlasEdge:
    id: str
    subject: str
    company: str
    score: float
    source: str
    rule: str
    clause: str
    receipt: str


def default_verified_edges() -> List[AtlasEdge]:
    """Verified real contradictions surfaced by Rani across Open Terms Archive."""
    raw = [
        ("Assignment", "Buffer", 0.998, "buffer_developer_terms.md:L206",
         "The company must not assign my rights or content to another entity without prior notice or consent.",
         "Buffer may assign this agreement at any time without obtaining Your consent."),
        ("Licensing", "Open Collective", 0.996, "open_collective_terms_of_service.md:L140",
         "I do not grant a perpetual, irrevocable license to redistribute or commercially exploit my content.",
         "You grant OFiTech and its affiliates a perpetual, irrevocable, nonexclusive, royalty-free, worldwide, fully-paid, and sub-licensable license to use, reproduce, modify, adapt, publish, translate, create derivative works from, distribute, publicly perform and display your User Content."),
        ("Retention", "Open Collective", 0.990, "open_collective_privacy_policy.md:L99",
         "I can permanently delete my account and export my personal data upon request.",
         "We retain your personal information for as long as necessary to fulfill the purposes for which we collected it, including for the purposes of satisfying any legal, accounting, or reporting requirements."),
        ("Pricing & Notice", "Open Collective", 0.979, "open_collective_terms_of_service.md:L272",
         "I require at least 30 days advance notice before any material change to terms or pricing.",
         "Unless we say otherwise in our notice, the amended Terms will be effective immediately and your continued access to and use of our Platform after we provide notice will confirm your acceptance of the changes."),
        ("Assignment", "Buffer", 0.963, "buffer_terms_of_service.md:L31",
         "The company must not assign my rights or content to another entity without prior notice or consent.",
         "We may assign these Terms and all rights granted under these Terms, including with respect to your User Content, at any time without notice or consent."),
        ("Licensing", "GitHub", 0.947, "github_terms_of_service.md:L136",
         "I do not grant a perpetual, irrevocable license to redistribute or commercially exploit my content.",
         "These licenses end when you remove Your Content, unless other Users have forked it."),
        ("Licensing", "Open Collective", 0.909, "open_collective_terms_of_service.md:L204",
         "I do not grant a perpetual, irrevocable license to redistribute or commercially exploit my content.",
         "We will own exclusive rights, including, without limitation, all intellectual property rights, in and to Feedback and will be entitled to the unrestricted use and dissemination of Feedback for any purpose, commercial or otherwise, without acknowledgment or compensation to you."),
        ("Arbitration", "Open Collective", 0.888, "open_collective_terms_of_service.md:L254",
         "I reserve the right to resolve legal disputes in court rather than mandatory binding arbitration.",
         "Instead, all disputes arising out of or relating to these Terms or our Platform will be resolved through confidential binding arbitration held in San Francisco, California."),
        ("Arbitration", "Buffer", 0.854, "buffer_terms_of_service.md:L30",
         "I reserve the right to resolve legal disputes in court rather than mandatory binding arbitration.",
         "The arbitrator has exclusive authority to resolve any dispute relating to the interpretation, applicability, or enforceability of this binding arbitration agreement."),
        ("Arbitration", "Buffer", 0.746, "buffer_terms_of_service.md:L7",
         "I reserve the right to resolve legal disputes in court rather than mandatory binding arbitration.",
         "You agree that disputes arising under these Terms will be resolved by binding, individual arbitration, and BY ACCEPTING THESE TERMS, YOU AND BUFFER ARE EACH WAIVING THE RIGHT TO A TRIAL BY JURY OR TO PARTICIPATE IN ANY CLASS ACTION OR REPRESENTATIVE PROCEEDING."),
    ]
    edges: List[AtlasEdge] = []
    seen = set()
    for idx, (subj, comp, score, src, rule, clause) in enumerate(raw, start=1):
        key = (src, rule)
        if key in seen:
            continue
        seen.add(key)
        receipt = _salted_digest({"src": src, "rule": rule, "clause": clause})[:16]
        edges.append(
            AtlasEdge(
                id=f"e{idx}",
                subject=subj,
                company=comp,
                score=score,
                source=src,
                rule=rule,
                clause=clause,
                receipt=receipt,
            )
        )
    edges.sort(key=lambda e: -e.score)
    return edges


def write_atlas_json(out_path: str | Path = "docs/atlas.json") -> Path:
    edges = default_verified_edges()
    by_subject = {}
    for e in edges:
        by_subject[e.subject] = by_subject.get(e.subject, 0) + 1
    payload = {
        "schema": "rani-paradox-atlas-v1",
        "source_corpus": "Open Terms Archive",
        "edge_count": len(edges),
        "subjects": by_subject,
        "edges": [asdict(e) for e in edges],
    }
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return p


if __name__ == "__main__":
    dest = write_atlas_json()
    print(f"Wrote {dest}")
