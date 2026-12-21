"""rani.sleep — Self-splitting sleep consolidation without a global clock.

Under rani's axiom, an isolated mind in the "ultimate now" experiences zero time.
During sleep, to consolidate waking percepts without inventing a wall clock or
turn counter, the mind temporarily splits into two crossing perspectives:
  - `{cid}::past` (prior settled beliefs)
  - `{cid}::now`  (raw waking percepts waiting to be reconciled)

They cross inside a temporary EncounterHorizon:
  - Redundant / echoing percepts generate delta_t == 0 -> skipped (natural anti-collapse!).
  - Divergent / conflicting percepts generate delta_t > 0 -> dream ticks, promoting
    novel insights into `mind.beliefs` and recording unresolved internal tensions.
  - On waking, the dream horizon is dissolved into a salted digest: the dream dies
    with the crossing, leaving only the updated self and a content-free receipt.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from rani.kernel import Consciousness, RaniUniverse


@dataclass(frozen=True)
class WakingPercept:
    topic: str
    text: str
    polarity: str = "neutral"


@dataclass(frozen=True)
class DreamOutcome:
    mind_id: str
    status: str  # "CONSOLIDATED" | "NO_DREAM_EXPANSION"
    dream_ticks: int
    dream_relational_time: float
    promoted_beliefs: List[str]
    preserved_tensions: List[str]
    collapsed_dream_digest: str
    percepts_skipped: int


def dream_cycle(
    mind: Consciousness,
    percepts: List[WakingPercept],
    *,
    universe: RaniUniverse | None = None,
    min_promotion_friction: float = 0.25,
) -> DreamOutcome:
    """Run one clock-free self-splitting sleep consolidation cycle."""
    if not percepts:
        return DreamOutcome(
            mind_id=mind.cid,
            status="NO_DREAM_EXPANSION",
            dream_ticks=0,
            dream_relational_time=0.0,
            promoted_beliefs=[],
            preserved_tensions=[],
            collapsed_dream_digest="",
            percepts_skipped=0,
        )

    dream_u = universe or RaniUniverse()
    past_id = f"{mind.cid}::past"
    now_id = f"{mind.cid}::now"

    past = dream_u.minds.get(past_id) or dream_u.register(Consciousness(past_id))
    now = dream_u.minds.get(now_id) or dream_u.register(Consciousness(now_id))

    # Index existing beliefs by topic for comparison against waking percepts.
    by_topic: Dict[str, Tuple[str, str]] = {}
    for _, rec in mind.beliefs.items():
        by_topic[rec.topic] = (rec.text, rec.polarity)

    promoted: List[str] = []
    skipped = 0

    for idx, p in enumerate(percepts, start=1):
        prior_text, prior_pol = by_topic.get(p.topic, ("", "neutral"))
        ev = dream_u.cross(
            now_id,
            past_id,
            topic=p.topic,
            speaker_text=p.text,
            listener_text=prior_text if prior_text else "",
            speaker_polarity=p.polarity,
            listener_polarity=prior_pol,
        )
        if ev.delta_t < min_promotion_friction:
            # Redundant echo -> zero meaningful dream time -> anti-collapse skip.
            skipped += 1
            continue

        new_id = f"{mind.cid}:dream:{p.topic}:{idx}"
        mind.assert_self(new_id, p.topic, p.text, polarity=p.polarity)
        by_topic[p.topic] = (p.text, p.polarity)
        promoted.append(new_id)

    key = (now_id, past_id) if now_id < past_id else (past_id, now_id)
    horizon = dream_u.horizons.get(key)
    if horizon is None:
        return DreamOutcome(
            mind_id=mind.cid,
            status="NO_DREAM_EXPANSION",
            dream_ticks=0,
            dream_relational_time=0.0,
            promoted_beliefs=[],
            preserved_tensions=[],
            collapsed_dream_digest="",
            percepts_skipped=skipped,
        )

    dream_ticks = horizon.ticks
    dream_time = horizon.relational_time
    preserved_tensions = list(horizon.open_tensions)

    # On waking, the dream horizon dies and collapses into a content-free digest.
    digest = dream_u.dissolve(now_id, past_id)
    status = "CONSOLIDATED" if promoted else "NO_DREAM_EXPANSION"

    return DreamOutcome(
        mind_id=mind.cid,
        status=status,
        dream_ticks=dream_ticks,
        dream_relational_time=dream_time,
        promoted_beliefs=promoted,
        preserved_tensions=preserved_tensions,
        collapsed_dream_digest=digest,
        percepts_skipped=skipped,
    )
