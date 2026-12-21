"""rani.frontier — Minimal Frontier Scheduler for N-node `rani cross`.

Wakes ONLY the highest-friction pairs across N nodes/claims, skips every
compatible pair at equilibrium (delta_t == 0), and outputs a ranked fracture
map with tamper-evident salted receipts.
"""

from __future__ import annotations

from dataclasses import dataclass
import heapq
from typing import Callable, List, Optional, Tuple

from rani.kernel import Consciousness, CrossingEvent, RaniUniverse, pair_key


@dataclass(frozen=True)
class ClaimNode:
    """A single document/claim entered into `rani cross`."""

    node_id: str
    source: str
    topic: str
    text: str
    polarity: str = "neutral"


@dataclass(frozen=True)
class FractureEntry:
    rank: int
    pair: Tuple[str, str]
    source_a: str
    source_b: str
    topic_a: str
    topic_b: str
    text_a: str
    text_b: str
    friction: float
    receipt_digest: str


@dataclass(frozen=True)
class CrossReport:
    status: str  # "EQUILIBRIUM" | "COLLISIONS_FOUND"
    nodes_compared: int
    pairs_evaluated: int
    pairs_at_equilibrium: int
    fracture_map: List[FractureEntry]


def rani_cross(
    nodes: List[ClaimNode],
    *,
    threshold: float = 0.20,
    max_fractures: int = 20,
    friction_fn: Optional[Callable[[str, str, bool], float]] = None,
) -> CrossReport:
    """Cross N ClaimNodes inside an isolated RaniUniverse.

    Only pairs exceeding `threshold` enter the ranked fracture map.
    Pairs from the same source are skipped so documents collide *against* each other.
    """
    u = RaniUniverse(friction_fn=friction_fn)
    for n in nodes:
        mind = u.register(Consciousness(n.node_id))
        mind.assert_self(f"{n.node_id}:c0", n.topic, n.text, polarity=n.polarity)

    # Priority queue ordered by highest friction first (max-heap via negation).
    heap: List[Tuple[float, int, ClaimNode, ClaimNode, CrossingEvent]] = []
    seq = 0
    evaluated = 0
    equilibrium_count = 0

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
            if ev.delta_t < threshold:
                equilibrium_count += 1
                continue
            seq += 1
            heapq.heappush(heap, (-ev.delta_t, seq, na, nb, ev))

    fractures: List[FractureEntry] = []
    rank = 0
    while heap and rank < max_fractures:
        neg_f, _, na, nb, ev = heapq.heappop(heap)
        rank += 1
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
                friction=round(-neg_f, 6),
                receipt_digest=ev.receipt_digest,
            )
        )

    status = "COLLISIONS_FOUND" if fractures else "EQUILIBRIUM"
    return CrossReport(
        status=status,
        nodes_compared=len(nodes),
        pairs_evaluated=evaluated,
        pairs_at_equilibrium=equilibrium_count,
        fracture_map=fractures,
    )
