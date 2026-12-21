"""rani.calibration — Strictly pair-isolated Self/Observer deltas & Brier scoring.

Fixes the cross-subject leak found in Fireweed v16 (`delta.py` matching Maya
against Dana): every comparison is keyed by `pair_key(self_id, observer_id)`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from rani.kernel import pair_key


@dataclass(frozen=True)
class ObservationDelta:
    pair: Tuple[str, str]
    topic: str
    self_claim: str
    observer_claim: str
    relation: str  # "agrees" | "disputes"
    self_confidence: float
    observer_confidence: float
    outcome: float  # 0.0 (false) or 1.0 (true)


@dataclass
class PairCalibration:
    pair: Tuple[str, str]
    deltas: List[ObservationDelta] = field(default_factory=list)

    def brier_self(self) -> float:
        if not self.deltas:
            return 0.0
        return round(
            sum((d.self_confidence - d.outcome) ** 2 for d in self.deltas) / len(self.deltas),
            6,
        )

    def brier_observer(self) -> float:
        if not self.deltas:
            return 0.0
        return round(
            sum((d.observer_confidence - d.outcome) ** 2 for d in self.deltas) / len(self.deltas),
            6,
        )

    def observer_earns_pushback(self) -> bool:
        """Earned pushback only when the observer is better calibrated within THIS pair."""
        if not self.deltas:
            return False
        return self.brier_observer() < self.brier_self()


class IsolatedCalibrationRegistry:
    """Guarantees zero cross-subject / cross-pair contamination."""

    def __init__(self) -> None:
        self._pairs: Dict[Tuple[str, str], PairCalibration] = {}

    def record(
        self,
        *,
        self_id: str,
        observer_id: str,
        topic: str,
        self_claim: str,
        observer_claim: str,
        relation: str,
        self_confidence: float,
        observer_confidence: float,
        outcome: float,
    ) -> ObservationDelta:
        key = pair_key(self_id, observer_id)
        cal = self._pairs.setdefault(key, PairCalibration(pair=key))
        delta = ObservationDelta(
            pair=key,
            topic=topic,
            self_claim=self_claim,
            observer_claim=observer_claim,
            relation=relation,
            self_confidence=self_confidence,
            observer_confidence=observer_confidence,
            outcome=outcome,
        )
        cal.deltas.append(delta)
        return delta

    def for_pair(self, a: str, b: str) -> PairCalibration:
        key = pair_key(a, b)
        return self._pairs.setdefault(key, PairCalibration(pair=key))
