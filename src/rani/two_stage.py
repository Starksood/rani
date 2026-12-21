"""rani.two_stage — Two-stage `rani cross` collision detector.

Stage 1 (cheap, fast): embedding cosine similarity filters to cross-source pairs
  that are actually about the same claim/topic (`raw_cosine_distance <= max_topic_distance`).
  Unrelated pairs never waste Stage 2 calls and never pollute the fracture map.

Stage 2 (precise): temperature=0.0 LLM judge classifies only surviving candidate pairs
  into `ENTAILS` (agreement -> 0.0), `UNRELATED` (0.0), or `CONTRADICTS` (high friction).
  Replaces brittle `_NEGATION_WORDS` heuristics ("without modification" vs "immutable").
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

from rani.frontier import ClaimNode, CrossReport, FractureEntry
from rani.kernel import Consciousness, RaniUniverse, pair_key
from rani.live_llm import chat_completion
from rani.semantic import EmbeddingClient


_JUDGE_SYSTEM = (
    "You are a strict logical entailment classifier. "
    "Given Claim A and Claim B, decide their relationship using EXACTLY ONE word:\n"
    "- ENTAILS : they mean the same thing, paraphrase each other, or agree.\n"
    "- CONTRADICTS : they make incompatible assertions that cannot both be true.\n"
    "- UNRELATED : they are about different subjects or constraints.\n"
    "Output ONLY one word: ENTAILS, CONTRADICTS, or UNRELATED."
)


def parse_verdict(raw: str) -> str:
    upper = raw.upper()
    if "CONTRADICT" in upper:
        return "CONTRADICTS"
    if "ENTAIL" in upper or "AGREE" in upper or "EQUIVALENT" in upper:
        return "ENTAILS"
    return "UNRELATED"


def llm_judge_pair(
    a: str,
    b: str,
    *,
    model: str = "qwen2.5-coder-3b",
    base_url: Optional[str] = None,
) -> str:
    kwargs = {}
    if base_url is not None:
        kwargs["base_url"] = base_url
    raw = chat_completion(
        model=model,
        system=_JUDGE_SYSTEM,
        user=f'Claim A: "{a}"\nClaim B: "{b}"\nVerdict:',
        temperature=0.0,
        max_tokens=8,
        **kwargs,
    )
    return parse_verdict(raw)


@dataclass(frozen=True)
class TwoStageDecision:
    stage: str          # "verbatim" | "stage1_filtered" | "stage2_judge"
    raw_cosine: float
    verdict: str        # "ENTAILS" | "CONTRADICTS" | "UNRELATED"
    friction: float


def classify_pair_two_stage(
    a: str,
    b: str,
    *,
    embed: EmbeddingClient,
    judge_fn: Callable[[str, str], str],
    max_topic_distance: float = 0.45,
) -> TwoStageDecision:
    norm_a = " ".join(a.lower().split())
    norm_b = " ".join(b.lower().split())
    if norm_a == norm_b:
        return TwoStageDecision("verbatim", 0.0, "ENTAILS", 0.0)

    dist = embed.raw_cosine_distance(a, b)
    if dist > max_topic_distance:
        return TwoStageDecision("stage1_filtered", dist, "UNRELATED", 0.0)

    verdict = judge_fn(a, b)
    if verdict == "CONTRADICTS":
        # Higher semantic closeness on a contradiction = sharper direct collision!
        friction = round(min(1.0, max(0.70, 1.0 - dist * 0.4)), 6)
        return TwoStageDecision("stage2_judge", dist, verdict, friction)

    return TwoStageDecision("stage2_judge", dist, verdict, 0.0)


def rani_cross_two_stage(
    nodes: List[ClaimNode],
    *,
    embed: EmbeddingClient,
    judge_fn: Callable[[str, str], str],
    max_topic_distance: float = 0.45,
    max_fractures: int = 20,
) -> Tuple[CrossReport, List[TwoStageDecision]]:
    """Run two-stage `rani cross` across N ClaimNodes."""
    decisions: DictWrapper = DictWrapper()
    decisions_log: List[TwoStageDecision] = []

    def _friction(a: str, b: str, _clash: bool) -> float:
        d = classify_pair_two_stage(
            a,
            b,
            embed=embed,
            judge_fn=judge_fn,
            max_topic_distance=max_topic_distance,
        )
        decisions_log.append(d)
        decisions.last = d
        return d.friction

    u = RaniUniverse(friction_fn=_friction)
    for n in nodes:
        mind = u.register(Consciousness(n.node_id))
        mind.assert_self(f"{n.node_id}:c0", n.topic, n.text, polarity=n.polarity)

    fractures: List[FractureEntry] = []
    evaluated = 0
    eq_count = 0

    raw_hits: List[Tuple[float, ClaimNode, ClaimNode, str]] = []
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            na, nb = nodes[i], nodes[j]
            if na.source == nb.source:
                continue
            evaluated += 1
            ev = u.cross(
                na.node_id,
                nb.node_id,
                topic=f"{na.topic}__vs__{nb.topic}",
                speaker_text=na.text,
                listener_text=nb.text,
                speaker_polarity=na.polarity,
                listener_polarity=nb.polarity,
            )
            if ev.delta_t == 0.0:
                eq_count += 1
                continue
            raw_hits.append((ev.delta_t, na, nb, ev.receipt_digest))

    raw_hits.sort(key=lambda row: -row[0])
    for rank, (fscore, na, nb, digest) in enumerate(raw_hits[:max_fractures], start=1):
        fractures.append(
            FractureEntry(
                rank=rank,
                pair=pair_key(na.node_id, nb.node_id),
                source_a=na.source,
                source_b=nb.source,
                topic_a=na.topic,
                topic_b=nb.topic,
                text_a=na.text,
                text_b=nb.text,
                friction=fscore,
                receipt_digest=digest,
            )
        )

    status = "COLLISIONS_FOUND" if fractures else "EQUILIBRIUM"
    report = CrossReport(
        status=status,
        nodes_compared=len(nodes),
        pairs_evaluated=evaluated,
        pairs_at_equilibrium=eq_count,
        fracture_map=fractures,
    )
    return report, decisions_log


class DictWrapper:
    def __init__(self) -> None:
        self.last: Optional[TwoStageDecision] = None
