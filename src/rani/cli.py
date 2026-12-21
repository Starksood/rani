"""rani.cli — `Rani — diff for meaning.` (Private. Open source. Local.)

Commands:
  rani pin <file> [--topic T] [--yes]     Pin vital facts from a local document
  rani cross <file> [--engine E]          Cross a Terms & Conditions / policy / doc against your life
  rani dissolve <source>                  Collapse a crossing into a content-free salted digest
  rani verify                             Re-hash and verify every pinned fact's byte-range receipt
  rani status                             Show pinned facts, active crossings, and dissolved seals
"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from typing import Callable, List, Optional

from rani.ingest import SourceClause, ingest_file
from rani.kernel import epistemic_friction
from rani.semantic import EmbeddingClient
from rani.store import LifeGraphStore, PinnedFact, StoredCrossing, StoredFracture, _salted_digest
from rani.two_stage import classify_pair_two_stage, llm_judge_pair


def _build_scorer(
    engine: str,
    *,
    judge_model: str,
    max_topic_distance: float,
) -> Callable[[str, str], tuple[str, str, float]]:
    if engine == "lexical":
        def _lex(a: str, b: str) -> tuple[str, str, float]:
            f = epistemic_friction(a, b)
            verdict = "CONTRADICTS" if f >= 0.45 else "ENTAILS"
            return ("lexical", verdict, f if verdict == "CONTRADICTS" else 0.0)
        return _lex

    embed = EmbeddingClient()
    if engine == "semantic":
        def _sem(a: str, b: str) -> tuple[str, str, float]:
            f = embed.semantic_friction(a, b)
            verdict = "CONTRADICTS" if f >= 0.45 else "ENTAILS"
            return ("semantic", verdict, f if verdict == "CONTRADICTS" else 0.0)
        return _sem

    if engine == "nli":
        from rani.nli import DeBERTaNLIVerifier

        nli = DeBERTaNLIVerifier()

        def _nli(a: str, b: str) -> tuple[str, str, float]:
            norm_a = " ".join(a.lower().split())
            norm_b = " ".join(b.lower().split())
            if norm_a == norm_b:
                return ("verbatim", "ENTAILS", 0.0)
            dist = embed.raw_cosine_distance(a, b)
            if dist > max_topic_distance:
                return ("stage1_filtered", "UNRELATED", 0.0)
            score = nli.score_bidirectional(b, a, min_threshold=0.65)
            return (
                "stage2_judge",
                score.verdict,
                score.min_contradiction if score.verdict == "CONTRADICTS" else 0.0,
            )

        return _nli

    # Default: two-stage (nomic-embed filter + local LLM entailment judge)
    judge = lambda a, b: llm_judge_pair(a, b, model=judge_model)

    def _two(a: str, b: str) -> tuple[str, str, float]:
        d = classify_pair_two_stage(a, b, embed=embed, judge_fn=judge, max_topic_distance=max_topic_distance)
        return (d.stage, d.verdict, d.friction)

    return _two


def cmd_pin(args: argparse.Namespace) -> int:
    store = LifeGraphStore(args.store)
    clauses = ingest_file(args.file, prefix="pin")
    if not clauses:
        print(f"No clauses found in {args.file}", file=sys.stderr)
        return 1

    pinned: List[PinnedFact] = []
    for cl in clauses:
        if args.yes:
            pinned.append(store.pin_clause(cl, topic=args.topic, polarity=args.polarity))
        else:
            ans = input(f"[L{cl.line_number}] {cl.text}\n  Pin to life graph? [y/N]: ").strip().lower()
            if ans in ("y", "yes"):
                pinned.append(store.pin_clause(cl, topic=args.topic, polarity=args.polarity))

    store.save()
    if args.json:
        print(
            json.dumps(
                {
                    "pinned": len(pinned),
                    "total_facts": len(store.facts),
                    "store": str(store.path),
                },
                indent=2,
            )
        )
    else:
        print(f"PINNED {len(pinned)} fact(s) from {Path(args.file).name} -> {store.path} (total: {len(store.facts)})")
    return 0


def cmd_cross(args: argparse.Namespace) -> int:
    store = LifeGraphStore(args.store)
    if not store.facts:
        print("Life graph is empty. Run `rani pin <file>` first.", file=sys.stderr)
        return 1

    doc_path = Path(args.file).expanduser().resolve()
    clauses = ingest_file(doc_path, prefix="doc")
    if not clauses:
        print(f"No clauses found in {doc_path}", file=sys.stderr)
        return 1

    scorer = _build_scorer(
        args.engine,
        judge_model=args.judge_model,
        max_topic_distance=args.max_topic_distance,
    )

    stage1_filtered = 0
    stage2_judged = 0
    evaluated = 0
    hits: List[tuple[float, PinnedFact, SourceClause, str]] = []

    for fact in store.facts.values():
        for cl in clauses:
            evaluated += 1
            stage, verdict, friction = scorer(fact.text, cl.text)
            if stage == "stage1_filtered":
                stage1_filtered += 1
            elif stage == "stage2_judge":
                stage2_judged += 1
            if verdict == "CONTRADICTS" and friction >= args.threshold:
                hits.append((friction, fact, cl, verdict))

    hits.sort(key=lambda row: -row[0])
    fractures: List[StoredFracture] = []
    for rank, (friction, fact, cl, verdict) in enumerate(hits[: args.max_fractures], start=1):
        receipt = _salted_digest(
            {
                "fact_id": fact.fact_id,
                "fact_receipt": fact.receipt_digest,
                "doc_sha256": cl.source_sha256,
                "doc_byte_start": cl.byte_start,
                "doc_byte_end": cl.byte_end,
                "friction": friction,
            }
        )
        fractures.append(
            StoredFracture(
                rank=rank,
                fact_id=fact.fact_id,
                fact_text=fact.text,
                fact_source=Path(fact.source_path).name,
                fact_line=fact.line_number,
                doc_text=cl.text,
                doc_source=doc_path.name,
                doc_line=cl.line_number,
                doc_byte_start=cl.byte_start,
                doc_byte_end=cl.byte_end,
                friction=friction,
                verdict=verdict,
                receipt_digest=receipt,
            )
        )

    doc_sha = clauses[0].source_sha256
    status = "COLLISIONS_FOUND" if fractures else "EQUILIBRIUM"
    crossing = StoredCrossing(
        source_key=doc_path.name,
        source_path=str(doc_path),
        source_sha256=doc_sha,
        status=status,
        pairs_evaluated=evaluated,
        stage1_filtered=stage1_filtered,
        stage2_judged=stage2_judged,
        fractures=fractures,
    )
    store.record_crossing(crossing)
    store.save()

    if args.json:
        print(
            json.dumps(
                {
                    "status": status,
                    "source": doc_path.name,
                    "pairs_evaluated": evaluated,
                    "stage1_filtered": stage1_filtered,
                    "stage2_judged": stage2_judged,
                    "fractures": [
                        {
                            "rank": f.rank,
                            "friction": f.friction,
                            "verdict": f.verdict,
                            "life_fact": f.fact_text,
                            "life_ref": f"{f.fact_source}:L{f.fact_line}",
                            "doc_clause": f.doc_text,
                            "doc_ref": f"{f.doc_source}:L{f.doc_line} [{f.doc_byte_start}:{f.doc_byte_end}]",
                            "receipt": f.receipt_digest[:16],
                        }
                        for f in fractures
                    ],
                },
                indent=2,
            )
        )
    else:
        if not fractures:
            print(f"EQUILIBRIUM · 0 collisions ({evaluated} pairs checked, {stage1_filtered} filtered early)")
        else:
            print(f"COLLISIONS_FOUND · {len(fractures)} fracture(s) in {doc_path.name} ({evaluated} pairs, {stage1_filtered} filtered early)")
            for f in fractures:
                print(f"\n  [{f.rank}] friction={f.friction:.3f}  receipt={f.receipt_digest[:16]}")
                print(f"      YOU ({f.fact_source}:L{f.fact_line}): {f.fact_text}")
                print(f"      DOC ({f.doc_source}:L{f.doc_line}): {f.doc_text}")
    return 0


def cmd_dissolve(args: argparse.Namespace) -> int:
    store = LifeGraphStore(args.store)
    digest = store.dissolve_crossing(args.source)
    if args.json:
        print(json.dumps({"dissolved": args.source, "collapsed_digest": digest}, indent=2))
    else:
        print(f"DISSOLVED {args.source} · sealed digest={digest[:16]}… (plaintext wiped; pinned life graph intact)")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    store = LifeGraphStore(args.store)
    res = store.verify_all_facts()
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        state = "VERIFIED" if res["all_valid"] else "TAMPER_DETECTED"
        print(f"{state} · {res['verified']}/{res['total']} pinned facts match source bytes")
        if res["failed_ids"]:
            print(f"  FAILED: {', '.join(res['failed_ids'])}")
    return 0 if res["all_valid"] else 2


def cmd_ui(args: argparse.Namespace) -> int:
    from rani.ui import serve_ui

    serve_ui(host=args.host, port=args.port, engine=args.engine)
    return 0


def cmd_gate(args: argparse.Namespace) -> int:
    from dataclasses import asdict
    from rani.clausegate import (
        emit_badge_json,
        format_annotations,
        format_markdown,
        git_changed_files,
        run_clausegate,
    )

    targets = args.files
    if args.changed_only:
        changed = {p.resolve() for p in git_changed_files(args.base_ref)}
        targets = [f for f in targets if Path(f).resolve() in changed]

    res = run_clausegate(
        args.rules,
        targets,
        engine=args.engine,
        threshold=args.threshold,
    )
    if args.badge:
        emit_badge_json(res, args.badge)
    if args.annotations:
        for ann in format_annotations(res):
            print(ann)
    if args.json:
        print(json.dumps(asdict(res), indent=2))
    else:
        print(format_markdown(res))
    return 2 if (args.fail_on_violation and res.status == "VIOLATIONS_FOUND") else 0


def cmd_status(args: argparse.Namespace) -> int:
    store = LifeGraphStore(args.store)
    active = sum(1 for c in store.crossings.values() if not c.dissolved)
    dissolved = sum(1 for c in store.crossings.values() if c.dissolved)
    if args.json:
        print(
            json.dumps(
                {
                    "store": str(store.path),
                    "pinned_facts": len(store.facts),
                    "active_crossings": active,
                    "dissolved_seals": dissolved,
                },
                indent=2,
            )
        )
    else:
        print(f"Rani · {store.path}")
        print(f"  pinned facts     : {len(store.facts)}")
        print(f"  active crossings : {active}")
        print(f"  dissolved seals  : {dissolved}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rani", description="Rani — diff for meaning. Private. Open source. Local.")
    p.add_argument("--store", default=None, help="Path to local graph store (default: ~/.rani/graph.json)")
    p.add_argument("--json", action="store_true", help="Emit JSON output")
    sub = p.add_subparsers(dest="command", required=True)

    sp_pin = sub.add_parser("pin", help="Pin vital facts from a local document")
    sp_pin.add_argument("file")
    sp_pin.add_argument("--topic", default="general")
    sp_pin.add_argument("--polarity", default="neutral", choices=["neutral", "positive", "negative"])
    sp_pin.add_argument("-y", "--yes", action="store_true", help="Confirm all extracted clauses automatically")
    sp_pin.set_defaults(func=cmd_pin)

    sp_cross = sub.add_parser("cross", help="Cross a document against your pinned life graph")
    sp_cross.add_argument("file")
    sp_cross.add_argument("--engine", default="two-stage", choices=["nli", "two-stage", "semantic", "lexical"])
    sp_cross.add_argument("--judge-model", default="qwen2.5-coder-3b")
    sp_cross.add_argument("--max-topic-distance", type=float, default=0.45)
    sp_cross.add_argument("--threshold", type=float, default=0.25)
    sp_cross.add_argument("--max-fractures", type=int, default=20)
    sp_cross.set_defaults(func=cmd_cross)

    sp_dis = sub.add_parser("dissolve", help="Collapse a crossing into a content-free salted digest")
    sp_dis.add_argument("source")
    sp_dis.set_defaults(func=cmd_dissolve)

    sp_ver = sub.add_parser("verify", help="Verify every pinned fact's byte-range receipt")
    sp_ver.set_defaults(func=cmd_verify)

    sp_st = sub.add_parser("status", help="Show local store summary")
    sp_st.set_defaults(func=cmd_status)

    sp_ui = sub.add_parser("ui", help="Launch local zero-cloud browser drop-zone")
    sp_ui.add_argument("--host", default="127.0.0.1")
    sp_ui.add_argument("--port", type=int, default=8765)
    sp_ui.add_argument("--engine", default=None, choices=["nli-bidirectional", "lexical"])
    sp_ui.set_defaults(func=cmd_ui)

    sp_gate = sub.add_parser("gate", help="ClauseGate: fail CI when files contradict pinned rules")
    sp_gate.add_argument("files", nargs="+")
    sp_gate.add_argument("--rules", default=".rani/rules.md")
    sp_gate.add_argument("--engine", default="lexical", choices=["lexical", "nli"])
    sp_gate.add_argument("--threshold", type=float, default=0.55)
    sp_gate.add_argument("--changed-only", action="store_true")
    sp_gate.add_argument("--base-ref", default="HEAD~1")
    sp_gate.add_argument("--annotations", action="store_true")
    sp_gate.add_argument("--badge", default=None, help="Write shields.io JSON badge to path")
    sp_gate.add_argument("--fail-on-violation", action="store_true")
    sp_gate.set_defaults(func=cmd_gate)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
