"""rani.narrative — Valmiki without the Belfry.

Replaces external metronomes (3-hour bell strikes, fixed infection deltas) with
relational time: a scene advances and secrets unlock ONLY when crossing characters
generate real epistemic friction. Pure agreement triggers HEAT_DEATH_CONVERGENCE.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from rani.kernel import CrossingEvent, RaniUniverse, pair_key


@dataclass(frozen=True)
class SceneBeat:
    status: str  # "EXPANDED" | "HEAT_DEATH_CONVERGENCE"
    relational_time: float
    ticks: int
    delta_t: float
    unlocked_secrets: List[str]
    event: CrossingEvent


def run_scene_beat(
    universe: RaniUniverse,
    *,
    speaker_id: str,
    listener_id: str,
    topic: str,
    speaker_text: str,
    listener_text: str,
    speaker_polarity: str = "neutral",
    listener_polarity: str = "neutral",
) -> SceneBeat:
    key = pair_key(speaker_id, listener_id)
    before_unlocked: Dict[str, set[str]] = {
        cid: {sid for sid, (_, _, u) in universe.minds[cid].secrets.items() if u}
        for cid in key
    }

    ev = universe.cross(
        speaker_id,
        listener_id,
        topic=topic,
        speaker_text=speaker_text,
        listener_text=listener_text,
        speaker_polarity=speaker_polarity,
        listener_polarity=listener_polarity,
    )
    horizon = universe.horizons[key]

    newly_unlocked: List[str] = []
    for cid in key:
        for sid, (_, text, u) in universe.minds[cid].secrets.items():
            if u and sid not in before_unlocked[cid]:
                newly_unlocked.append(f"{cid}:{sid}={text}")

    status = "HEAT_DEATH_CONVERGENCE" if (ev.delta_t == 0.0 or horizon.heat_death) else "EXPANDED"
    return SceneBeat(
        status=status,
        relational_time=horizon.relational_time,
        ticks=horizon.ticks,
        delta_t=ev.delta_t,
        unlocked_secrets=newly_unlocked,
        event=ev,
    )
