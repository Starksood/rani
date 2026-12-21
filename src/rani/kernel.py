"""rani.kernel — Pure, zero-wall-clock relational-time kernel (Fireweed 2.0).

Core axiom:
  - A single consciousness in isolation lives in a timeless present ("now"):
    no global clock, no intrinsic decay, no global version counter.
  - Time starts at Epoch 0 only when two consciousnesses cross paths.
  - Time advances only in the expanding space of friction/divergence between them.
  - Convergence (pure agreement / mirroring) adds zero ticks (delta_t = 0).
  - Dissolution collapses the pair's timeline into a content-free salted digest,
    leaving all bystander pairs untouched.

Zero external dependencies. Zero wall-clock reads (no time/datetime).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
import json
from typing import Callable, Dict, Iterable, List, Optional, Tuple


def canonical_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def pair_key(a: str, b: str) -> Tuple[str, str]:
    """Canonical unordered key for a crossing of two distinct consciousnesses."""
    if not a or not b:
        raise ValueError("consciousness IDs must be non-empty")
    if a == b:
        raise ValueError("a consciousness cannot cross paths with itself via pair_key; use self_now()")
    return (a, b) if a < b else (b, a)


def _token_set(text: str) -> set[str]:
    cleaned = "".join(ch.lower() if ch.isalnum() else " " for ch in text)
    return {tok for tok in cleaned.split() if len(tok) > 1}


def epistemic_friction(perspective_a: str, perspective_b: str, *, polarity_clash: bool = False) -> float:
    """Measure relational divergence in [0.0, 1.0] between two perspectives.

    0.0 = identical perspective (sycophancy / convergence -> zero time passes).
    1.0 = complete divergence / contradiction (maximum relational expansion).

    Verbatim / normalized identical text ALWAYS returns 0.0, even if callers
    mistakenly pass polarity_clash=True (fixes the echo floor bug).
    """
    norm_a = " ".join(perspective_a.lower().split())
    norm_b = " ".join(perspective_b.lower().split())
    if norm_a == norm_b:
        return 0.0

    ta = _token_set(perspective_a)
    tb = _token_set(perspective_b)
    if not ta and not tb:
        return 0.0
    union = ta | tb
    overlap = len(ta & tb) / len(union) if union else 1.0
    base = 1.0 - overlap
    if polarity_clash and base > 0.0:
        return round(min(1.0, max(0.5, base + 0.4)), 6)
    return round(min(1.0, max(0.0, base)), 6)


@dataclass(frozen=True)
class ClaimRecord:
    """A timeless self-statement or pair-scoped observation."""

    claim_id: str
    holder: str
    topic: str
    text: str
    polarity: str = "neutral"  # "positive" | "negative" | "neutral"
    strength: float = 1.0      # timeless self-beliefs start and stay at 1.0 in isolation


@dataclass
class Consciousness:
    """An isolated mind. Holds timeless self-state with no intrinsic clock."""

    cid: str
    beliefs: Dict[str, ClaimRecord] = field(default_factory=dict)
    secrets: Dict[str, Tuple[float, str, bool]] = field(default_factory=dict)
    # secret_id -> (expansion_threshold, text, unlocked)
    invariants: List[str] = field(default_factory=list)

    def assert_self(self, claim_id: str, topic: str, text: str, polarity: str = "neutral") -> ClaimRecord:
        """Update the ultimate now. Advances ZERO clocks and causes ZERO decay."""
        rec = ClaimRecord(claim_id=claim_id, holder=self.cid, topic=topic, text=text, polarity=polarity, strength=1.0)
        self.beliefs[claim_id] = rec
        return rec

    def add_secret(self, secret_id: str, expansion_threshold: float, text: str) -> None:
        self.secrets[secret_id] = (expansion_threshold, text, False)


@dataclass(frozen=True)
class CrossingEvent:
    """Immutable record of a single crossing step inside a pair's horizon."""

    epoch_tick: int
    speaker: str
    listener: str
    topic: str
    speaker_text: str
    listener_text: str
    friction: float
    delta_t: float
    receipt_digest: str


@dataclass
class EncounterHorizon:
    """The universe of time shared exclusively by one pair of consciousnesses.

    Does not exist before first crossing. Stops advancing when separated or converged.
    """

    key: Tuple[str, str]
    relational_time: float = 0.0
    ticks: int = 0
    max_expansion: float = 0.0
    events: List[CrossingEvent] = field(default_factory=list)
    open_tensions: List[str] = field(default_factory=list)
    separated: bool = False
    dissolved: bool = False
    collapsed_digest: Optional[str] = None
    # Pair-scoped memory salience (never global): claim_id -> strength in [0.0, 1.0]
    shared_salience: Dict[str, float] = field(default_factory=dict)

    @property
    def heat_death(self) -> bool:
        """True if the pair has stopped generating divergence over its recent steps."""
        if len(self.events) < 2:
            return False
        return all(ev.delta_t == 0.0 for ev in self.events[-2:])


class RaniUniverse:
    """Container of consciousnesses and strictly pair-isolated EncounterHorizons.

    Notice what is intentionally MISSING:
      - No global turn counter
      - No global version integer
      - No wall clock / datetime
      - No global decay pass over all nodes
    """

    def __init__(
        self,
        *,
        nonce_fn: Optional[Callable[[], bytes]] = None,
        friction_fn: Optional[Callable[[str, str, bool], float]] = None,
    ) -> None:
        self.minds: Dict[str, Consciousness] = {}
        self.horizons: Dict[Tuple[str, str], EncounterHorizon] = {}
        self._nonce_fn = nonce_fn or (lambda: sha256(b"deterministic-default").digest()[:16])
        self._friction_fn = friction_fn or (lambda a, b, clash: epistemic_friction(a, b, polarity_clash=clash))
        self._collapsed_residues: Dict[Tuple[str, str], str] = {}

    def register(self, mind: Consciousness) -> Consciousness:
        if mind.cid in self.minds:
            raise ValueError(f"consciousness already registered: {mind.cid}")
        self.minds[mind.cid] = mind
        return mind

    def _require(self, cid: str) -> Consciousness:
        if cid not in self.minds:
            raise KeyError(f"unknown consciousness: {cid}")
        return self.minds[cid]

    def _make_receipt(self, payload: dict) -> str:
        nonce = self._nonce_fn()
        body = canonical_json(payload).encode("utf-8")
        # Salted RFC 6962-style leaf digest: 0x00 || uint32_be(len(nonce)) || nonce || body
        header = b"\x00" + len(nonce).to_bytes(4, "big") + nonce
        return sha256(header + body).hexdigest()

    def cross(
        self,
        speaker_id: str,
        listener_id: str,
        *,
        topic: str,
        speaker_text: str,
        listener_text: str,
        speaker_polarity: str = "neutral",
        listener_polarity: str = "neutral",
        decay_rate: float = 0.08,
    ) -> CrossingEvent:
        """Cross two consciousnesses. Starts time on first meeting; advances only on friction."""
        speaker = self._require(speaker_id)
        listener = self._require(listener_id)
        key = pair_key(speaker_id, listener_id)

        horizon = self.horizons.get(key)
        if horizon is None:
            horizon = EncounterHorizon(key=key)
            self.horizons[key] = horizon
        if horizon.dissolved:
            # A dissolved timeline cannot be resumed; a fresh epoch 0 is born.
            horizon = EncounterHorizon(key=key)
            self.horizons[key] = horizon

        horizon.separated = False
        polarity_clash = (
            speaker_polarity != "neutral"
            and listener_polarity != "neutral"
            and speaker_polarity != listener_polarity
        )
        friction = round(min(1.0, max(0.0, float(self._friction_fn(speaker_text, listener_text, polarity_clash)))), 6)

        # Core law: zero friction => zero relational time passes (delta_t == 0.0).
        delta_t = friction
        if delta_t > 0.0:
            horizon.ticks += 1
            horizon.relational_time = round(horizon.relational_time + delta_t, 6)
            horizon.max_expansion = max(horizon.max_expansion, friction)
            if polarity_clash:
                tension_label = f"{topic}:{speaker_id}_vs_{listener_id}@t{horizon.ticks}"
                horizon.open_tensions.append(tension_label)

            # Relational decay: ONLY shared memories inside THIS pair fade, proportional to delta_t.
            for claim_id in list(horizon.shared_salience.keys()):
                horizon.shared_salience[claim_id] = round(
                    max(0.0, horizon.shared_salience[claim_id] - decay_rate * delta_t),
                    6,
                )

            # Register / reinforce this topic inside this pair's horizon.
            horizon.shared_salience[topic] = 1.0

            # Secrets unlock ONLY via relational expansion (never a global turn or bell!).
            for mind in (speaker, listener):
                for sid, (thresh, text, unlocked) in list(mind.secrets.items()):
                    if not unlocked and horizon.relational_time >= thresh:
                        mind.secrets[sid] = (thresh, text, True)

        receipt = self._make_receipt(
            {
                "pair": list(key),
                "tick": horizon.ticks,
                "speaker": speaker_id,
                "listener": listener_id,
                "topic": topic,
                "friction": friction,
                "delta_t": delta_t,
            }
        )
        event = CrossingEvent(
            epoch_tick=horizon.ticks,
            speaker=speaker_id,
            listener=listener_id,
            topic=topic,
            speaker_text=speaker_text,
            listener_text=listener_text,
            friction=friction,
            delta_t=delta_t,
            receipt_digest=receipt,
        )
        horizon.events.append(event)
        return event

    def separate(self, a: str, b: str) -> None:
        """Pause relational time upon separation without destroying history."""
        key = pair_key(a, b)
        horizon = self.horizons.get(key)
        if horizon is not None and not horizon.dissolved:
            horizon.separated = True

    def dissolve(self, a: str, b: str) -> str:
        """Collapse a pair's timeline into a content-free salted residue (Ember-style erasure).

        Time literally dies for this crossing. All bystander horizons stay intact.
        """
        key = pair_key(a, b)
        horizon = self.horizons.get(key)
        if horizon is None:
            raise KeyError(f"no encounter horizon for pair {key}")
        residue = self._make_receipt(
            {
                "collapsed_pair": list(key),
                "final_ticks": horizon.ticks,
                "event_digests": [e.receipt_digest for e in horizon.events],
            }
        )
        # Drop plaintext history, tensions, and salience permanently.
        horizon.events.clear()
        horizon.open_tensions.clear()
        horizon.shared_salience.clear()
        horizon.relational_time = 0.0
        horizon.ticks = 0
        horizon.max_expansion = 0.0
        horizon.separated = True
        horizon.dissolved = True
        horizon.collapsed_digest = residue
        self._collapsed_residues[key] = residue
        return residue

    def collapsed_residue(self, a: str, b: str) -> Optional[str]:
        return self._collapsed_residues.get(pair_key(a, b))

    def has_time_started(self, a: str, b: str) -> bool:
        key = pair_key(a, b)
        horizon = self.horizons.get(key)
        return bool(horizon and not horizon.dissolved and horizon.relational_time > 0.0)
