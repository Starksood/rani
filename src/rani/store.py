"""rani.store — Private, local, receipt-backed Life Graph store.

Zero external dependencies. Stored locally (default: `~/.rani/graph.json`,
overridable via `RANI_HOME` or `--store`).

Every pinned fact carries:
  - exact source path + SHA-256 + (byte_start, byte_end) span
  - salted SHA-256 receipt digest
  - explicit user confirmation flag

Every crossing is strictly isolated per external source. Calling `dissolve()`
permanently removes plaintext fractures for that source while leaving only a
content-free salted digest — and leaving every pinned fact and bystander crossing intact.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
import os
from pathlib import Path
from typing import Dict, List, Optional

from rani.ingest import SourceClause, verify_span


def default_store_path() -> Path:
    env_home = os.environ.get("RANI_HOME")
    base = Path(env_home).expanduser() if env_home else (Path.home() / ".rani")
    return base / "graph.json"


def _salted_digest(payload: dict, nonce: Optional[bytes] = None) -> str:
    n = nonce if nonce is not None else os.urandom(16)
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return sha256(b"\x00" + len(n).to_bytes(4, "big") + n + body).hexdigest()


@dataclass
class PinnedFact:
    fact_id: str
    topic: str
    text: str
    source_path: str
    source_sha256: str
    byte_start: int
    byte_end: int
    line_number: int
    polarity: str = "neutral"
    receipt_digest: str = ""
    confirmed: bool = True


@dataclass
class StoredFracture:
    rank: int
    fact_id: str
    fact_text: str
    fact_source: str
    fact_line: int
    doc_text: str
    doc_source: str
    doc_line: int
    doc_byte_start: int
    doc_byte_end: int
    friction: float
    verdict: str
    receipt_digest: str


@dataclass
class StoredCrossing:
    source_key: str
    source_path: str
    source_sha256: str
    status: str  # "EQUILIBRIUM" | "COLLISIONS_FOUND" | "DISSOLVED"
    pairs_evaluated: int
    stage1_filtered: int
    stage2_judged: int
    fractures: List[StoredFracture] = field(default_factory=list)
    dissolved: bool = False
    collapsed_digest: Optional[str] = None


class LifeGraphStore:
    def __init__(self, path: Optional[Path | str] = None) -> None:
        self.path = Path(path).expanduser().resolve() if path else default_store_path()
        self.facts: Dict[str, PinnedFact] = {}
        self.crossings: Dict[str, StoredCrossing] = {}
        if self.path.exists():
            self._load()

    def _load(self) -> None:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.facts = {k: PinnedFact(**v) for k, v in data.get("facts", {}).items()}
        self.crossings = {}
        for k, v in data.get("crossings", {}).items():
            fracs = [StoredFracture(**f) for f in v.get("fractures", [])]
            copy = dict(v)
            copy["fractures"] = fracs
            self.crossings[k] = StoredCrossing(**copy)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "rani-life-graph-v1",
            "facts": {k: asdict(v) for k, v in sorted(self.facts.items())},
            "crossings": {k: asdict(v) for k, v in sorted(self.crossings.items())},
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        tmp.replace(self.path)

    def pin_clause(self, clause: SourceClause, *, topic: str = "general", polarity: str = "neutral") -> PinnedFact:
        fact_id = f"f_{len(self.facts) + 1:04d}"
        # Avoid duplicate IDs if items were removed
        while fact_id in self.facts:
            num = int(fact_id.split("_")[1]) + 1
            fact_id = f"f_{num:04d}"
        receipt = _salted_digest(
            {
                "fact_id": fact_id,
                "source_sha256": clause.source_sha256,
                "byte_start": clause.byte_start,
                "byte_end": clause.byte_end,
                "text": clause.text,
            }
        )
        fact = PinnedFact(
            fact_id=fact_id,
            topic=topic,
            text=clause.text,
            source_path=clause.source_path,
            source_sha256=clause.source_sha256,
            byte_start=clause.byte_start,
            byte_end=clause.byte_end,
            line_number=clause.line_number,
            polarity=polarity,
            receipt_digest=receipt,
            confirmed=True,
        )
        self.facts[fact_id] = fact
        return fact

    def record_crossing(self, crossing: StoredCrossing) -> None:
        self.crossings[crossing.source_key] = crossing

    def dissolve_crossing(self, source_key_or_name: str) -> str:
        target_key = None
        if source_key_or_name in self.crossings:
            target_key = source_key_or_name
        else:
            for k, c in self.crossings.items():
                if Path(c.source_path).name == source_key_or_name or c.source_path == source_key_or_name:
                    target_key = k
                    break
        if target_key is None:
            raise KeyError(f"no crossing found for: {source_key_or_name}")

        c = self.crossings[target_key]
        collapsed = _salted_digest(
            {
                "dissolved_source": c.source_key,
                "source_sha256": c.source_sha256,
                "fracture_digests": [f.receipt_digest for f in c.fractures],
            }
        )
        # Permanently wipe plaintext fracture quotes and source path details.
        c.fractures = []
        c.status = "DISSOLVED"
        c.dissolved = True
        c.collapsed_digest = collapsed
        c.source_path = "[dissolved]"
        self.save()
        return collapsed

    def verify_all_facts(self) -> Dict[str, object]:
        ok: List[str] = []
        failed: List[str] = []
        for fid, f in sorted(self.facts.items()):
            if verify_span(f.source_path, f.source_sha256, f.byte_start, f.byte_end, f.text):
                ok.append(fid)
            else:
                failed.append(fid)
        return {
            "total": len(self.facts),
            "verified": len(ok),
            "failed": len(failed),
            "failed_ids": failed,
            "all_valid": len(failed) == 0,
        }
