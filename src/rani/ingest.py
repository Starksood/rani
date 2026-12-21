"""rani.ingest — Deterministic clause splitter with exact UTF-8 byte-range receipts."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import re
from typing import List


class _HTMLTextExtractor(HTMLParser):
    """Zero-dependency HTML -> clean clause text extractor (skips script/style/nav)."""

    _SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "nav", "footer"})
    _BLOCK_TAGS = frozenset({"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br", "tr", "section", "article"})

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._parts: List[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_depth += 1
        elif t in self._BLOCK_TAGS and self._skip_depth == 0:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif t in self._BLOCK_TAGS and self._skip_depth == 0:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._parts.append(data)

    def get_text(self) -> str:
        return "".join(self._parts)


def html_bytes_to_text(raw: bytes) -> str:
    parser = _HTMLTextExtractor()
    parser.feed(raw.decode("utf-8", errors="replace"))
    return parser.get_text()


@dataclass(frozen=True)
class SourceClause:
    clause_id: str
    source_path: str
    source_sha256: str
    text: str
    byte_start: int
    byte_end: int
    line_number: int


_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


def file_sha256(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def split_bytes_into_clauses(
    raw: bytes,
    *,
    source_path: str,
    prefix: str = "cl",
    min_chars: int = 12,
) -> List[SourceClause]:
    """Split UTF-8 bytes into clauses preserving exact (byte_start, byte_end) spans."""
    text = raw.decode("utf-8")
    digest = sha256(raw).hexdigest()
    clauses: List[SourceClause] = []

    cursor = 0
    idx = 0
    for part in _SENTENCE_SPLIT_RE.split(text):
        stripped = part.strip()
        if not stripped:
            continue
        pos = text.find(stripped, cursor)
        if pos == -1:
            pos = text.find(stripped)
        if pos == -1:
            continue
        end_pos = pos + len(stripped)
        cursor = end_pos

        # Skip pure markdown headings / decorative rules unless substantial
        cleaned = stripped.lstrip("#*-• ").strip()
        if len(cleaned) < min_chars:
            continue

        byte_start = len(text[:pos].encode("utf-8"))
        byte_end = len(text[:end_pos].encode("utf-8"))
        line_number = text.count("\n", 0, pos) + 1
        idx += 1
        clauses.append(
            SourceClause(
                clause_id=f"{prefix}_{idx:04d}",
                source_path=source_path,
                source_sha256=digest,
                text=cleaned,
                byte_start=byte_start,
                byte_end=byte_end,
                line_number=line_number,
            )
        )
    return clauses


def pdf_bytes_to_text(raw: bytes) -> str:
    """Optional local PDF extraction using `pypdf` (keeps core zero-dep)."""
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("PDF ingestion requires optional dependency: pypdf") from exc
    import io

    reader = PdfReader(io.BytesIO(raw))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(pages)


def ingest_file(path: str | Path, *, prefix: str = "cl") -> List[SourceClause]:
    p = Path(path).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"source file not found: {p}")
    raw = p.read_bytes()
    suffix = p.suffix.lower()
    if suffix in (".html", ".htm", ".pdf"):
        # Extract clean visible text; receipt SHA-256 still binds to original raw file bytes.
        extracted = html_bytes_to_text(raw) if suffix in (".html", ".htm") else pdf_bytes_to_text(raw)
        digest = sha256(raw).hexdigest()
        clauses = split_bytes_into_clauses(extracted.encode("utf-8"), source_path=str(p), prefix=prefix)
        return [
            SourceClause(
                clause_id=c.clause_id,
                source_path=c.source_path,
                source_sha256=digest,
                text=c.text,
                byte_start=c.byte_start,
                byte_end=c.byte_end,
                line_number=c.line_number,
            )
            for c in clauses
        ]
    return split_bytes_into_clauses(raw, source_path=str(p), prefix=prefix)


def verify_span(source_path: str, expected_sha256: str, byte_start: int, byte_end: int, expected_text: str) -> bool:
    """Re-hash source file and re-slice exact byte range. Returns False on any tamper."""
    p = Path(source_path)
    if not p.exists():
        return False
    raw = p.read_bytes()
    if sha256(raw).hexdigest() != expected_sha256:
        return False
    sliced = raw[byte_start:byte_end].decode("utf-8", errors="replace").lstrip("#*-• ").strip()
    return sliced == expected_text
