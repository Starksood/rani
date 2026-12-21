"""Experiment 4: Self-splitting sleep consolidation without a global clock."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rani import Consciousness, WakingPercept, dream_cycle


def main() -> None:
    # Case A: Redundant waking percepts (pure echo of existing beliefs).
    m_echo = Consciousness("aria")
    m_echo.assert_self("b1", "archive", "Keep every raw source immutable.", polarity="positive")
    m_echo.assert_self("b2", "trust", "Verify claims against evidence.", polarity="positive")

    echo_outcome = dream_cycle(
        m_echo,
        [
            WakingPercept("archive", "Keep every raw source immutable.", polarity="positive"),
            WakingPercept("trust", "Verify claims against evidence.", polarity="positive"),
        ],
    )

    # Case B: Mixed waking percepts (1 echo + 1 contradiction + 1 genuine novelty).
    m_mixed = Consciousness("aria")
    m_mixed.assert_self("b1", "archive", "Keep every raw source immutable.", polarity="positive")
    m_mixed.assert_self("b2", "trust", "Verify claims against evidence.", polarity="positive")

    mixed_outcome = dream_cycle(
        m_mixed,
        [
            WakingPercept("archive", "Keep every raw source immutable.", polarity="positive"),
            WakingPercept("trust", "Skip verification when urgent.", polarity="negative"),
            WakingPercept("sleep", "Consolidation runs only on internal friction.", polarity="positive"),
        ],
    )

    report = {
        "experiment": "4_self_splitting_sleep_consolidation",
        "echo_case": {
            "status": echo_outcome.status,
            "dream_ticks": echo_outcome.dream_ticks,
            "dream_relational_time": echo_outcome.dream_relational_time,
            "percepts_skipped": echo_outcome.percepts_skipped,
            "promoted_beliefs": echo_outcome.promoted_beliefs,
            "belief_count_after": len(m_echo.beliefs),
            "collapsed_dream_digest_prefix": echo_outcome.collapsed_dream_digest[:16],
        },
        "mixed_case": {
            "status": mixed_outcome.status,
            "dream_ticks": mixed_outcome.dream_ticks,
            "dream_relational_time": mixed_outcome.dream_relational_time,
            "percepts_skipped": mixed_outcome.percepts_skipped,
            "promoted_beliefs": mixed_outcome.promoted_beliefs,
            "preserved_tensions": mixed_outcome.preserved_tensions,
            "belief_count_after": len(m_mixed.beliefs),
            "collapsed_dream_digest_prefix": mixed_outcome.collapsed_dream_digest[:16],
        },
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
