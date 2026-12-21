"""rani.semantic — Embedding-backed semantic distance for rani.kernel.

Zero external dependencies (stdlib urllib + math). Connects to LM Studio's
OpenAI-compatible `/v1/embeddings` endpoint (e.g. `text-embedding-nomic-embed-text-v1.5`).

Important scientific note:
  Pure cosine distance measures *semantic divergence* (different meaning / topic),
  NOT logical negation on its own ("X is allowed" and "X is not allowed" often share
  very high cosine similarity!). We expose BOTH `raw_cosine_distance()` and a
  combined `semantic_friction()` so experiments can measure both honestly.
"""

from __future__ import annotations

import json
import math
import os
import re
import urllib.request
from typing import Dict, List, Optional, Tuple


DEFAULT_EMBED_URL = os.environ.get("RANI_LLM_BASE_URL", "http://127.0.0.1:1235/v1")
DEFAULT_EMBED_MODEL = os.environ.get("RANI_EMBED_MODEL", "text-embedding-nomic-embed-text-v1.5")

_NEGATION_WORDS = frozenset(
    {
        "no",
        "not",
        "never",
        "none",
        "nothing",
        "cannot",
        "can't",
        "won't",
        "don't",
        "doesn't",
        "didn't",
        "isn't",
        "aren't",
        "wasn't",
        "weren't",
        "shouldn't",
        "mustn't",
        "without",
        "forbid",
        "forbidden",
        "prohibit",
        "prohibited",
        "skip",
        "delete",
        "drop",
        "deny",
        "refuse",
        "forged",
        "false",
        "impossible",
        "fail",
        "failed",
    }
)


def cosine_similarity(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def _negation_count(text: str) -> int:
    tokens = re.findall(r"[a-z']+", text.lower())
    return sum(1 for t in tokens if t in _NEGATION_WORDS)


class EmbeddingClient:
    """Cached OpenAI-compatible embeddings client."""

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_EMBED_URL,
        model: str = DEFAULT_EMBED_MODEL,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._cache: Dict[str, List[float]] = {}

    def embed(self, text: str) -> List[float]:
        norm = text.strip()
        if norm in self._cache:
            return self._cache[norm]
        url = f"{self.base_url}/embeddings"
        payload = {"model": self.model, "input": norm}
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        vec = data["data"][0]["embedding"]
        self._cache[norm] = vec
        return vec

    def raw_cosine_distance(self, a: str, b: str) -> float:
        """Return 1 - cosine_similarity(embed(a), embed(b)), clamped to [0.0, 1.0]."""
        norm_a = " ".join(a.lower().split())
        norm_b = " ".join(b.lower().split())
        if norm_a == norm_b:
            return 0.0
        sim = cosine_similarity(self.embed(a), self.embed(b))
        return round(min(1.0, max(0.0, 1.0 - sim)), 6)

    def semantic_friction(
        self,
        a: str,
        b: str,
        polarity_clash: bool = False,
        *,
        similarity_floor: float = 0.12,
    ) -> float:
        """Calibrated semantic friction in [0.0, 1.0].

        - Verbatim / normalized identical text -> ALWAYS 0.0.
        - Pure synonym / paraphrase agreement (cosine distance <= similarity_floor,
          no polarity/negation flip) -> 0.0 (collapses synonym noise to heat death).
        - Explicit polarity clash OR negation-parity flip on high-similarity claims
          (same topic, opposite assertion!) -> high friction.
        """
        norm_a = " ".join(a.lower().split())
        norm_b = " ".join(b.lower().split())
        if norm_a == norm_b:
            return 0.0

        dist = self.raw_cosine_distance(a, b)
        neg_flip = (_negation_count(a) % 2) != (_negation_count(b) % 2)

        # Same topic, opposite claim (explicit negation or polarity clash):
        if polarity_clash or (neg_flip and dist < 0.45):
            return round(min(1.0, max(0.65, 1.0 - dist * 0.5)), 6)

        # Synonym / paraphrase agreement collapses cleanly to zero time:
        if dist <= similarity_floor:
            return 0.0

        # Rescale remaining divergence smoothly into (0.0, 1.0]
        scaled = (dist - similarity_floor) / (1.0 - similarity_floor)
        return round(min(1.0, max(0.0, scaled)), 6)
