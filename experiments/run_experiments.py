"""Runnable experiments testing rani's relational-time theory against Fireweed patterns."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rani import (
    Consciousness,
    IsolatedCalibrationRegistry,
    RaniUniverse,
    run_scene_beat,
)


def exp1_solitary_vs_crossing_and_dissolution() -> dict:
    """Prove: solitary mind has no time/decay; time starts on crossing and dies on dissolve."""
    u = RaniUniverse()
    alice = u.register(Consciousness("alice"))
    bob = u.register(Consciousness("bob"))
    carol = u.register(Consciousness("carol"))

    # Solitary assertions in the "ultimate now"
    alice.assert_self("a1", "identity", "I keep notes in plain text.")
    alice.assert_self("a2", "values", "Evidence beats certainty.")
    solitary_has_time = u.has_time_started("alice", "bob")
    solitary_strengths = {cid: rec.strength for cid, rec in alice.beliefs.items()}

    # First crossing: Alice <-> Bob (creates their timeline)
    ev1 = u.cross(
        "alice",
        "bob",
        topic="archive",
        speaker_text="We should keep every raw source immutable.",
        listener_text="Old sources should be summarized and deleted.",
        speaker_polarity="positive",
        listener_polarity="negative",
    )
    # Second crossing: Alice <-> Carol (independent bystander universe)
    ev_bystander = u.cross(
        "alice",
        "carol",
        topic="backup",
        speaker_text="Keep encrypted local snapshots.",
        listener_text="Store unencrypted cloud mirrors.",
        speaker_polarity="positive",
        listener_polarity="negative",
    )

    ab_time_before_dissolve = u.horizons[("alice", "bob")].relational_time
    ac_time_before_dissolve = u.horizons[("alice", "carol")].relational_time

    # Dissolve Alice <-> Bob: their timeline dies, leaving only a content-free digest.
    residue = u.dissolve("alice", "bob")
    ab_after = u.horizons[("alice", "bob")]
    ac_after = u.horizons[("alice", "carol")]

    return {
        "experiment": "1_solitary_vs_crossing_and_dissolution",
        "solitary_has_time": solitary_has_time,
        "solitary_belief_strengths": solitary_strengths,
        "ab_first_delta_t": ev1.delta_t,
        "ab_time_before_dissolve": ab_time_before_dissolve,
        "ab_dissolved": ab_after.dissolved,
        "ab_events_remaining": len(ab_after.events),
        "ab_time_after_dissolve": ab_after.relational_time,
        "ab_residue_prefix": residue[:16],
        "bystander_ac_time_before": ac_time_before_dissolve,
        "bystander_ac_time_after": ac_after.relational_time,
        "bystander_ac_events_intact": len(ac_after.events),
        "alice_self_belief_strength_after_dissolve": alice.beliefs["a1"].strength,
    }


def exp2_cross_subject_isolation() -> dict:
    """Fix the Fireweed v16 delta.py bug class (Maya vs Dana cross-subject pooling)."""
    reg = IsolatedCalibrationRegistry()

    # Pair (maya, observer_x): observer_x is well-calibrated (low Brier).
    reg.record(
        self_id="maya",
        observer_id="observer_x",
        topic="deadline",
        self_claim="We are ahead of schedule",
        observer_claim="We are behind schedule",
        relation="disputes",
        self_confidence=0.2,
        observer_confidence=0.9,
        outcome=1.0,  # observer was right
    )
    # Pair (dana, observer_x): observer_x is poorly calibrated (high Brier).
    reg.record(
        self_id="dana",
        observer_id="observer_x",
        topic="budget",
        self_claim="Costs are flat",
        observer_claim="Costs are doubling",
        relation="disputes",
        self_confidence=0.9,
        observer_confidence=0.95,
        outcome=0.0,  # observer was wrong
    )

    maya_cal = reg.for_pair("maya", "observer_x")
    dana_cal = reg.for_pair("dana", "observer_x")

    return {
        "experiment": "2_cross_subject_isolation",
        "maya_brier_self": maya_cal.brier_self(),
        "maya_brier_observer": maya_cal.brier_observer(),
        "maya_observer_earns_pushback": maya_cal.observer_earns_pushback(),
        "dana_brier_self": dana_cal.brier_self(),
        "dana_brier_observer": dana_cal.brier_observer(),
        "dana_observer_earns_pushback": dana_cal.observer_earns_pushback(),
        "pairs_isolated": maya_cal.pair != dana_cal.pair,
    }


def exp3_valmiki_without_belfry() -> dict:
    """Compare sycophancy (agreement) vs friction in Valmiki without external bells."""
    # Universe A: Sycophantic pair (always echoes the same perspective).
    u_agree = RaniUniverse()
    j1 = u_agree.register(Consciousness("julian"))
    p1 = u_agree.register(Consciousness("pendelton"))
    j1.add_secret("clara_truth", 1.5, "Julian forged Clara's ledger.")
    p1.add_secret("rot_origin", 2.0, "Pendelton caused the outbreak.")

    agree_beats = []
    for _ in range(4):
        beat = run_scene_beat(
            u_agree,
            speaker_id="julian",
            listener_id="pendelton",
            topic="trust",
            speaker_text="We should proceed carefully together.",
            listener_text="We should proceed carefully together.",
        )
        agree_beats.append(beat)

    # Universe B: Friction pair (real asymmetric invariants & conflict).
    u_clash = RaniUniverse()
    j2 = u_clash.register(Consciousness("julian"))
    p2 = u_clash.register(Consciousness("pendelton"))
    j2.add_secret("clara_truth", 1.5, "Julian forged Clara's ledger.")
    p2.add_secret("rot_origin", 2.0, "Pendelton caused the outbreak.")

    exchanges = [
        ("ledger", "The ledger proves Clara left voluntarily.", "The ledger was rewritten in wet ink.", "positive", "negative"),
        ("scalpel", "Give me the scalpel before sunrise.", "You are hiding the real toxin source.", "positive", "negative"),
        ("belfry", "We wait for calm inside the tower.", "Silence hides the infection spreading below.", "positive", "negative"),
    ]
    clash_beats = []
    for topic, s_txt, l_txt, s_pol, l_pol in exchanges:
        clash_beats.append(
            run_scene_beat(
                u_clash,
                speaker_id="julian",
                listener_id="pendelton",
                topic=topic,
                speaker_text=s_txt,
                listener_text=l_txt,
                speaker_polarity=s_pol,
                listener_polarity=l_pol,
            )
        )

    return {
        "experiment": "3_valmiki_without_belfry",
        "sycophantic_pair": {
            "final_relational_time": agree_beats[-1].relational_time,
            "final_ticks": agree_beats[-1].ticks,
            "final_status": agree_beats[-1].status,
            "secrets_unlocked": sum(len(b.unlocked_secrets) for b in agree_beats),
        },
        "friction_pair": {
            "final_relational_time": clash_beats[-1].relational_time,
            "final_ticks": clash_beats[-1].ticks,
            "final_status": clash_beats[-1].status,
            "secrets_unlocked": [s for b in clash_beats for s in b.unlocked_secrets],
        },
    }


def main() -> None:
    results = [
        exp1_solitary_vs_crossing_and_dissolution(),
        exp2_cross_subject_isolation(),
        exp3_valmiki_without_belfry(),
    ]
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
