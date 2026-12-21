"""rani.ui — Zero-cloud localhost web interface for `Rani — diff for meaning.`"""

from __future__ import annotations

import base64
from dataclasses import asdict
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import time
from typing import Dict, List, Optional

from rani.ingest import html_bytes_to_text, pdf_bytes_to_text, split_bytes_into_clauses
from rani.kernel import epistemic_friction
from rani.starter_pack import EVERYDAY_RIGHTS_PACK
from rani.store import _salted_digest


_WEB_HTML = Path(__file__).resolve().parent / "web" / "index.html"
_SESSIONS: Dict[str, dict] = {}


def _detect_engine():
    try:
        from rani.nli import DeBERTaNLIVerifier  # noqa: F401
        return "nli-bidirectional"
    except Exception:
        return "lexical"


def _run_cross(rules: List[str], filename: str, raw_bytes: bytes, engine_name: str) -> dict:
    t0 = time.time()
    suffix = Path(filename).suffix.lower()
    if suffix in (".html", ".htm"):
        extracted = html_bytes_to_text(raw_bytes).encode("utf-8")
    elif suffix == ".pdf":
        extracted = pdf_bytes_to_text(raw_bytes).encode("utf-8")
    else:
        extracted = raw_bytes

    clauses = [c for c in split_bytes_into_clauses(extracted, source_path=filename, prefix="ui") if len(c.text) >= 24]
    doc_sha = sha256(raw_bytes).hexdigest()

    pairs_evaluated = 0
    stage1_filtered = 0
    fractures = []

    use_nli = engine_name == "nli-bidirectional"
    embed = None
    nli = None
    if use_nli:
        from rani.nli import DeBERTaNLIVerifier
        from rani.semantic import EmbeddingClient, cosine_similarity

        base_url = os.environ.get("RANI_LLM_BASE_URL", "http://127.0.0.1:1235/v1")
        nli = DeBERTaNLIVerifier()
        try:
            embed = EmbeddingClient(base_url=base_url)
            rule_vecs = [embed.embed(r) for r in rules]
            clause_vecs = [embed.embed(c.text) for c in clauses]
        except Exception:
            embed = None
            rule_vecs = []
            clause_vecs = []

    for ri, rule in enumerate(rules):
        for ci, cl in enumerate(clauses):
            pairs_evaluated += 1
            if use_nli and embed is not None:
                dist = 1.0 - cosine_similarity(rule_vecs[ri], clause_vecs[ci])
                if dist > 0.42:
                    stage1_filtered += 1
                    continue
                sc = nli.score_bidirectional(cl.text, rule, min_threshold=0.65)
                if sc.verdict == "CONTRADICTS":
                    score = sc.min_contradiction
                else:
                    continue
            elif use_nli and nli is not None:
                sc = nli.score_bidirectional(cl.text, rule, min_threshold=0.65)
                if sc.verdict == "CONTRADICTS":
                    score = sc.min_contradiction
                else:
                    continue
            else:
                f = epistemic_friction(rule, cl.text)
                if f < 0.72:
                    continue
                score = f

            receipt = _salted_digest(
                {"doc_sha256": doc_sha, "line": cl.line_number, "byte_start": cl.byte_start, "byte_end": cl.byte_end, "rule": rule}
            )
            fractures.append(
                {
                    "rule": rule,
                    "clause": cl.text,
                    "line": cl.line_number,
                    "byte_start": cl.byte_start,
                    "byte_end": cl.byte_end,
                    "score": round(float(score), 4),
                    "receipt": receipt,
                }
            )

    fractures.sort(key=lambda r: -r["score"])
    session_id = _salted_digest({"doc_sha256": doc_sha, "n": len(fractures)})[:16]
    _SESSIONS[session_id] = {"doc_sha256": doc_sha, "receipts": [f["receipt"] for f in fractures], "fractures": fractures}

    return {
        "session_id": session_id,
        "filename": filename,
        "engine": engine_name,
        "pairs_evaluated": pairs_evaluated,
        "stage1_filtered": stage1_filtered,
        "elapsed_sec": round(time.time() - t0, 2),
        "fractures": fractures[:25],
    }


def make_handler(engine_name: str):
    class Handler(BaseHTTPRequestHandler):
        def _send_cors(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")

        def _send_json(self, payload: dict, status: int = 200) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self._send_cors()
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self._send_cors()
            self.end_headers()

        def do_GET(self) -> None:
            if self.path == "/" or self.path.startswith("/index"):
                html = _WEB_HTML.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
                return
            if self.path == "/api/starter":
                self._send_json({"engine": engine_name, "rules": [asdict(r) for r in EVERYDAY_RIGHTS_PACK]})
                return
            self._send_json({"error": "not found"}, 404)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length else b"{}"
            data = json.loads(raw.decode("utf-8"))
            if self.path == "/api/cross":
                rules = [str(r).strip() for r in data.get("rules", []) if str(r).strip()]
                filename = str(data.get("filename") or "document.txt")
                if data.get("file_b64"):
                    doc_bytes = base64.b64decode(data["file_b64"])
                else:
                    doc_bytes = str(data.get("text") or "").encode("utf-8")
                try:
                    out = _run_cross(rules, filename, doc_bytes, engine_name)
                    self._send_json(out)
                except Exception as exc:
                    self._send_json({"error": str(exc)}, 500)
                return
            if self.path == "/api/dissolve":
                sid = str(data.get("session_id") or "")
                sess = _SESSIONS.pop(sid, None)
                if sess is None:
                    self._send_json({"error": "unknown session"}, 404)
                    return
                digest = _salted_digest({"doc_sha256": sess["doc_sha256"], "receipts": sess["receipts"]})
                sess["fractures"].clear()
                self._send_json({"dissolved": True, "collapsed_digest": digest})
                return
            self._send_json({"error": "not found"}, 404)

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

    return Handler


def serve_ui(*, host: str = "127.0.0.1", port: int = 8765, engine: Optional[str] = None) -> None:
    engine_name = engine or _detect_engine()
    server = HTTPServer((host, port), make_handler(engine_name))
    print(f"Rani UI running locally at http://{host}:{port}  (engine={engine_name})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nRani UI stopped.")
