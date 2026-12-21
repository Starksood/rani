"""rani.clausegate — CI Policy & Promise Gate (Phase 2).

Features:
  - Checks target docs/specs/policies against pinned promises (default: `.rani/rules.md`).
  - Inline GitHub Actions workflow annotations (`::error file=...,line=...::`).
  - Collapsible `<details>` Rule <-> Clause diff blocks in Markdown output.
  - Shields.io endpoint JSON badge (`emit_badge_json()`).
  - `--changed-only` git diff mode to skip unchanged files in CI.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
from typing import Callable, List, Optional, Tuple

from rani.ingest import ingest_file
from rani.kernel import epistemic_friction
from rani.store import _salted_digest


@dataclass(frozen=True)
class GateFinding:
    rule: str
    rule_line: int
    file: str
    line: int
    byte_start: int
    byte_end: int
    clause: str
    score: float
    receipt: str


@dataclass(frozen=True)
class GateResult:
    status: str  # "EQUILIBRIUM" | "VIOLATIONS_FOUND"
    rules_count: int
    files_checked: int
    pairs_evaluated: int
    engine: str
    findings: List[GateFinding]


def load_rules(rules_path: str | Path) -> List[Tuple[int, str]]:
    p = Path(rules_path).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"rules file not found: {p}")
    rules: List[Tuple[int, str]] = []
    for line_no, raw in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        cleaned = s.lstrip("*-• ").strip()
        if len(cleaned) >= 12:
            rules.append((line_no, cleaned))
    return rules


def git_changed_files(base_ref: str = "HEAD~1", repo_dir: str | Path = ".") -> List[Path]:
    """Return existing modified/added files relative to `base_ref`."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_dir), "diff", "--name-only", "--diff-filter=ACMR", base_ref],
            capture_output=True,
            text=True,
            check=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    root = Path(repo_dir).resolve()
    out: List[Path] = []
    for line in proc.stdout.splitlines():
        rel = line.strip()
        if not rel:
            continue
        cand = (root / rel).resolve()
        if cand.exists() and cand.is_file():
            out.append(cand)
    return out


def _make_gate_scorer(engine: str, *, threshold: float) -> Callable[[str, str], Optional[float]]:
    if engine == "nli":
        from rani.nli import DeBERTaNLIVerifier

        nli = DeBERTaNLIVerifier()

        def _nli(rule: str, clause: str) -> Optional[float]:
            sc = nli.score_bidirectional(clause, rule, min_threshold=threshold)
            return sc.min_contradiction if sc.verdict == "CONTRADICTS" else None

        return _nli

    def _lex(rule: str, clause: str) -> Optional[float]:
        # Conservative lexical mode for zero-dep CI: requires topic overlap + opposing stance cue
        f = epistemic_friction(rule, clause)
        r_low = rule.lower()
        c_low = clause.lower()
        r_toks = {t.strip(".,;:!?()\"'") for t in r_low.split() if len(t) > 3}
        c_toks = {t.strip(".,;:!?()\"'") for t in c_low.split() if len(t) > 3}
        shared = r_toks & c_toks
        if not shared:
            return None

        refusal_cues = ("not ", "never ", "rather than ", "without ", "must not", "do not", "no ")
        impose_cues = (
            "mandatory",
            "binding",
            "waive",
            "waiving",
            "immediately",
            "perpetual",
            "irrevocable",
            "skip",
            "without notice",
            "without encryption",
            "without consent",
        )

        r_refuses = any(cue in r_low for cue in refusal_cues)
        c_imposes = any(cue in c_low for cue in impose_cues)
        c_refuses = any(cue in c_low for cue in refusal_cues)
        r_imposes = any(cue in r_low for cue in impose_cues)

        if ((r_refuses and c_imposes) or (c_refuses and r_imposes) or (r_refuses != c_refuses)) and f >= threshold:
            return f
        return None

    return _lex


def run_clausegate(
    rules_path: str | Path,
    target_paths: List[str | Path],
    *,
    engine: str = "lexical",
    threshold: float = 0.55,
    max_findings: int = 25,
) -> GateResult:
    rules = load_rules(rules_path)
    if not rules:
        raise ValueError(f"no rules found in {rules_path}")

    scorer = _make_gate_scorer(engine, threshold=threshold)
    findings: List[GateFinding] = []
    pairs_evaluated = 0
    files_checked = 0

    for tp in target_paths:
        p = Path(tp).expanduser().resolve()
        if not p.exists() or not p.is_file():
            continue
        files_checked += 1
        clauses = ingest_file(p, prefix="cg")
        for r_line, r_text in rules:
            for cl in clauses:
                pairs_evaluated += 1
                score = scorer(r_text, cl.text)
                if score is not None:
                    receipt = _salted_digest(
                        {
                            "rule_line": r_line,
                            "file_sha256": cl.source_sha256,
                            "byte_start": cl.byte_start,
                            "byte_end": cl.byte_end,
                            "score": score,
                        }
                    )[:16]
                    findings.append(
                        GateFinding(
                            rule=r_text,
                            rule_line=r_line,
                            file=p.name,
                            line=cl.line_number,
                            byte_start=cl.byte_start,
                            byte_end=cl.byte_end,
                            clause=cl.text,
                            score=round(float(score), 4),
                            receipt=receipt,
                        )
                    )

    findings.sort(key=lambda f: -f.score)
    findings = findings[:max_findings]
    status = "VIOLATIONS_FOUND" if findings else "EQUILIBRIUM"
    return GateResult(
        status=status,
        rules_count=len(rules),
        files_checked=files_checked,
        pairs_evaluated=pairs_evaluated,
        engine=engine,
        findings=findings,
    )


def format_annotations(result: GateResult) -> List[str]:
    """Emit GitHub Actions workflow error annotations for inline PR diffs."""
    out: List[str] = []
    for f in result.findings:
        msg = f"Rani ClauseGate ({f.score:.2f}, receipt {f.receipt}): contradicts pinned rule '{f.rule}'"
        safe_msg = msg.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        out.append(f"::error file={f.file},line={f.line},title=Rani ClauseGate::{safe_msg}")
    return out


def format_markdown(result: GateResult) -> str:
    """Format a sticky-comment-ready Markdown report with collapsible Rule <-> Clause diffs."""
    marker = "<!-- rani-clausegate-sticky -->"
    if result.status == "EQUILIBRIUM":
        return (
            f"{marker}\n"
            f"### Rani ClauseGate: EQUILIBRIUM\n\n"
            f"0 violations across **{result.files_checked}** file(s), "
            f"**{result.rules_count}** pinned rule(s), **{result.pairs_evaluated}** pairs "
            f"(engine: `{result.engine}`)."
        )
    lines = [
        marker,
        f"### Rani ClauseGate: {len(result.findings)} promise collision(s) found",
        "",
        f"Checked **{result.files_checked}** file(s) against **{result.rules_count}** pinned rule(s) (engine: `{result.engine}`).",
        "",
        "| # | Score | Ref | Receipt |",
        "|---:|---:|---|---|",
    ]
    for i, f in enumerate(result.findings, start=1):
        lines.append(f"| {i} | `{f.score:.3f}` | `{f.file}:L{f.line}` | `{f.receipt}` |")
    lines.append("")
    for i, f in enumerate(result.findings, start=1):
        lines.extend(
            [
                f"<details><summary><strong>#{i}</strong> · <code>{f.file}:L{f.line}</code> · score <code>{f.score:.3f}</code></summary>",
                "",
                "```diff",
                f"- PINNED RULE (L{f.rule_line}): {f.rule}",
                f"+ DOC CLAUSE  (L{f.line}): {f.clause}",
                "```",
                f"Receipt: `{f.receipt}` · Byte span: `[{f.byte_start}:{f.byte_end}]`",
                "",
                "</details>",
                "",
            ]
        )
    return "\n".join(lines).rstrip()


def badge_payload(result: GateResult) -> dict:
    """Return a shields.io endpoint JSON payload for README badges."""
    passing = result.status == "EQUILIBRIUM"
    return {
        "schemaVersion": 1,
        "label": "ClauseGate",
        "message": "passing" if passing else f"{len(result.findings)} collision(s)",
        "color": "brightgreen" if passing else "red",
    }


def emit_badge_json(result: GateResult, out_path: str | Path) -> Path:
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(badge_payload(result), indent=2) + "\n", encoding="utf-8")
    return p
