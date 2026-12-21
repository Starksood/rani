"""Unit tests for rani's relational-time invariants."""

from __future__ import annotations

import ast
from pathlib import Path
import unittest

from rani import (
    ClaimNode,
    Consciousness,
    IsolatedCalibrationRegistry,
    RaniUniverse,
    WakingPercept,
    dream_cycle,
    epistemic_friction,
    pair_key,
    rani_cross,
    run_scene_beat,
)


class TestRaniInvariants(unittest.TestCase):
    def test_kernel_has_no_wall_clock_imports(self) -> None:
        kernel_path = Path(__file__).resolve().parents[1] / "src" / "rani" / "kernel.py"
        tree = ast.parse(kernel_path.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertNotIn("time", imported)
        self.assertNotIn("datetime", imported)
        self.assertNotIn("random", imported)

    def test_pair_key_is_canonical_and_rejects_self(self) -> None:
        self.assertEqual(pair_key("bob", "alice"), ("alice", "bob"))
        with self.assertRaises(ValueError):
            pair_key("alice", "alice")

    def test_solitary_mind_is_timeless(self) -> None:
        u = RaniUniverse()
        a = u.register(Consciousness("alice"))
        u.register(Consciousness("bob"))
        rec = a.assert_self("c1", "focus", "Calm awareness")
        self.assertEqual(rec.strength, 1.0)
        self.assertFalse(u.has_time_started("alice", "bob"))

    def test_pure_agreement_produces_zero_time_and_heat_death(self) -> None:
        u = RaniUniverse()
        u.register(Consciousness("a"))
        u.register(Consciousness("b"))
        b1 = run_scene_beat(
            u,
            speaker_id="a",
            listener_id="b",
            topic="weather",
            speaker_text="The rain is calm tonight.",
            listener_text="The rain is calm tonight.",
        )
        b2 = run_scene_beat(
            u,
            speaker_id="b",
            listener_id="a",
            topic="weather",
            speaker_text="The rain is calm tonight.",
            listener_text="The rain is calm tonight.",
        )
        self.assertEqual(b1.delta_t, 0.0)
        self.assertEqual(b2.relational_time, 0.0)
        self.assertEqual(b2.ticks, 0)
        self.assertEqual(b2.status, "HEAT_DEATH_CONVERGENCE")

    def test_dissolve_collapses_only_target_pair(self) -> None:
        u = RaniUniverse()
        u.register(Consciousness("alice"))
        u.register(Consciousness("bob"))
        u.register(Consciousness("carol"))

        u.cross(
            "alice",
            "bob",
            topic="secret",
            speaker_text="Hide the key under the floor.",
            listener_text="Burn the lock and leave.",
            speaker_polarity="positive",
            listener_polarity="negative",
        )
        u.cross(
            "alice",
            "carol",
            topic="map",
            speaker_text="Head north past the ridge.",
            listener_text="Sail south across the bay.",
            speaker_polarity="positive",
            listener_polarity="negative",
        )

        carol_time_before = u.horizons[("alice", "carol")].relational_time
        residue = u.dissolve("alice", "bob")
        self.assertTrue(len(residue) == 64)
        self.assertTrue(u.horizons[("alice", "bob")].dissolved)
        self.assertEqual(u.horizons[("alice", "bob")].events, [])
        self.assertEqual(u.horizons[("alice", "bob")].relational_time, 0.0)
        self.assertEqual(u.collapsed_residue("bob", "alice"), residue)
        # Bystander horizon untouched.
        self.assertFalse(u.horizons[("alice", "carol")].dissolved)
        self.assertEqual(u.horizons[("alice", "carol")].relational_time, carol_time_before)

    def test_cross_subject_calibration_is_isolated(self) -> None:
        reg = IsolatedCalibrationRegistry()
        reg.record(
            self_id="maya",
            observer_id="obs",
            topic="t",
            self_claim="a",
            observer_claim="b",
            relation="disputes",
            self_confidence=0.9,
            observer_confidence=0.9,
            outcome=1.0,
        )
        reg.record(
            self_id="dana",
            observer_id="obs",
            topic="t",
            self_claim="a",
            observer_claim="b",
            relation="disputes",
            self_confidence=0.9,
            observer_confidence=0.9,
            outcome=0.0,
        )
        self.assertEqual(len(reg.for_pair("maya", "obs").deltas), 1)
        self.assertEqual(len(reg.for_pair("dana", "obs").deltas), 1)
        self.assertNotEqual(reg.for_pair("maya", "obs").brier_self(), reg.for_pair("dana", "obs").brier_self())

    def test_sleep_skips_echo_and_dissolves_dream(self) -> None:
        m = Consciousness("aria")
        m.assert_self("b1", "archive", "Keep every raw source immutable.", polarity="positive")
        out = dream_cycle(m, [WakingPercept("archive", "Keep every raw source immutable.", polarity="positive")])
        self.assertEqual(out.status, "NO_DREAM_EXPANSION")
        self.assertEqual(out.dream_ticks, 0)
        self.assertEqual(out.promoted_beliefs, [])
        self.assertEqual(out.percepts_skipped, 1)
        self.assertEqual(len(out.collapsed_dream_digest), 64)

    def test_sleep_consolidates_friction_and_preserves_tension(self) -> None:
        m = Consciousness("aria")
        m.assert_self("b1", "trust", "Verify claims against evidence.", polarity="positive")
        out = dream_cycle(m, [WakingPercept("trust", "Skip verification when urgent.", polarity="negative")])
        self.assertEqual(out.status, "CONSOLIDATED")
        self.assertEqual(out.dream_ticks, 1)
        self.assertEqual(len(out.promoted_beliefs), 1)
        self.assertEqual(len(out.preserved_tensions), 1)
        self.assertEqual(len(out.collapsed_dream_digest), 64)

    def test_verbatim_echo_returns_zero_even_with_polarity_clash(self) -> None:
        self.assertEqual(
            epistemic_friction("Same exact claim.", "same   exact claim.", polarity_clash=True),
            0.0,
        )

    def test_frontier_rani_cross_skips_same_source_and_ranks_fractures(self) -> None:
        nodes = [
            ClaimNode("a1", "doc_a", "t1", "Keep raw logs immutable.", "positive"),
            ClaimNode("a2", "doc_a", "t2", "Different claim inside same doc.", "negative"),
            ClaimNode("b1", "doc_b", "t1", "Keep raw logs immutable.", "positive"),
            ClaimNode("b2", "doc_b", "t1", "Delete raw logs immediately.", "negative"),
        ]
        rep = rani_cross(nodes, threshold=0.25)
        self.assertEqual(rep.status, "COLLISIONS_FOUND")
        self.assertEqual(rep.pairs_evaluated, 4)  # 2x2 cross-source only
        self.assertTrue(all(f.source_a != f.source_b for f in rep.fracture_map))
        self.assertEqual(rep.fracture_map[0].friction, max(f.friction for f in rep.fracture_map))


if __name__ == "__main__":
    unittest.main()
