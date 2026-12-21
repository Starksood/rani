"""rani.clausegate — CI Policy & Promise Gate (ClauseGate).

Checks target docs/specs/policies against a team's pinned promises file
(default: `.rani/rules.md`). Exits non-zero when a promise is contradicted.
Emits clean GitHub-ready Markdown summary + exact SHA-256 receipts.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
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

        # User rule expressing prohibition / opt-out vs clause imposing the restricted thing
        refusal_cues = ("not ", "never ", "rather than ", "without ", "must not", "do not", "no ")
        impose_cues = ("mandatory", "binding", "waive", "waiving", "immediately", "perpetual", "irrevocable", "skip", "without notice", "without encryption", "without consent")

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


def format_markdown(result: GateResult) -> str:
    if result.status == "EQUILIBRIUM":
        return (
            f"### Rani ClauseGate: EQUILIBRIUM\n\n"
            f"0 violations across **{result.files_checked}** file(s), "
            f"**{result.rules_count}** pinned rule(s), **{result.pairs_evaluated}** pairs "
            f"(engine: `{result.engine}`)."
        )
    lines = [
        f"### Rani ClauseGate: {len(result.findings)} promise collision(s) found",
        "",
        f"Checked **{result.files_checked}** file(s) against **{result.rules_count}** pinned rule(s) (engine: `{result.engine}`).",
        "",
        "| # | Score | Pinned Rule | Contradicting Clause | Ref | Receipt |",
        "|---:|---:|---|---|---|---|",
    ]
    for i, f in enumerate(result.findings, start=1):
        r_esc = f.rule.replace("|", "\\|")
        c_esc = f.clause.replace("|", "\\|")
        lines.append(f"| {i} | `{f.score:.3f}` | {r_esc} | {c_esc} | `{f.file}:L{f.line}` | `{f.receipt}` |")
    return "\n".join(lines)
