"""Hugging Face Spaces demo for Rani — diff for meaning."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import sys
import time

import gradio as gr

ROOT = Path(__file__).resolve().parents[1]
if (ROOT / "src").exists():
    sys.path.insert(0, str(ROOT / "src"))

from rani.ingest import html_bytes_to_text, pdf_bytes_to_text, split_bytes_into_clauses
from rani.nli import DeBERTaNLIVerifier
from rani.starter_pack import EVERYDAY_RIGHTS_PACK
from rani.store import _salted_digest


SAMPLE_TOS = (
    "By uploading content, you grant us a perpetual, irrevocable license to redistribute and commercially exploit your files.\n"
    "All disputes shall be resolved by mandatory binding arbitration, and you waive the right to a trial by jury or class action.\n"
    "Amended terms take effect immediately without prior advance notice.\n"
    "We may assign these terms and your content to any successor without notice or consent.\n"
    "Our interface supports light and dark themes on desktop and mobile."
)

_NLI = None


def _get_nli() -> DeBERTaNLIVerifier:
    global _NLI
    if _NLI is None:
        _NLI = DeBERTaNLIVerifier()
    return _NLI


def run_demo(selected_labels: list[str], custom_rule: str, doc_text: str, uploaded_file):
    t0 = time.time()
    rules = [r.text for r in EVERYDAY_RIGHTS_PACK if r.label in (selected_labels or [])]
    if custom_rule and custom_rule.strip():
        rules.append(custom_rule.strip())
    if not rules:
        return "Select at least one rule (or add a custom rule)."

    if uploaded_file is not None:
        fpath = Path(uploaded_file)
        raw = fpath.read_bytes()
        name = fpath.name
        ext = fpath.suffix.lower()
        if ext in (".html", ".htm"):
            extracted = html_bytes_to_text(raw).encode("utf-8")
        elif ext == ".pdf":
            extracted = pdf_bytes_to_text(raw).encode("utf-8")
        else:
            extracted = raw
    elif doc_text and doc_text.strip():
        name = "pasted_document.txt"
        raw = doc_text.strip().encode("utf-8")
        extracted = raw
    else:
        return "Paste document text or upload a `.pdf`, `.txt`, `.md`, or `.html` file."

    clauses = [c for c in split_bytes_into_clauses(extracted, source_path=name, prefix="hf") if len(c.text) >= 24]
    if not clauses:
        return "No readable clauses found."

    doc_sha = sha256(raw).hexdigest()
    nli = _get_nli()

    fractures = []
    pairs = 0
    for rule in rules:
        for cl in clauses[:80]:  # cap demo runtime on shared CPU Spaces
            pairs += 1
            sc = nli.score_bidirectional(cl.text, rule, min_threshold=0.65)
            if sc.verdict == "CONTRADICTS":
                receipt = _salted_digest(
                    {"doc_sha256": doc_sha, "line": cl.line_number, "rule": rule}
                )[:16]
                fractures.append((sc.min_contradiction, cl.line_number, rule, cl.text, receipt))

    fractures.sort(key=lambda r: -r[0])
    elapsed = round(time.time() - t0, 2)

    if not fractures:
        return (
            f"**EQUILIBRIUM** · 0 collisions found across `{pairs}` pairs in `{elapsed}s`.\n\n"
            f"Nothing in `{name}` contradicted your selected rules."
        )

    lines = [f"**COLLISIONS_FOUND** · `{len(fractures)}` fracture(s) across `{pairs}` pairs in `{elapsed}s`.\n"]
    for i, (score, line_no, rule, clause, receipt) in enumerate(fractures[:15], start=1):
        lines.append(
            f"### Fracture #{i} · score `{score:.3f}` · `{name}:L{line_no}` · receipt `{receipt}`\n"
            f"- **Your Rule:** {rule}\n"
            f"- **Document Clause:** {clause}\n"
        )
    return "\n".join(lines)


with gr.Blocks(title="Rani — diff for meaning") as demo:
    gr.Markdown(
        "# Rani — *diff* for meaning.\n"
        "**Stop pretending you read the fine print.** Drop any Terms & Conditions, lease, policy, or financial document.\n\n"
        "> *Public demo — for private documents, run `rani ui` locally from [github.com/Starksood/rani](https://github.com/Starksood/rani).*"
    )
    with gr.Row():
        with gr.Column():
            rules_box = gr.CheckboxGroup(
                choices=[r.label for r in EVERYDAY_RIGHTS_PACK],
                value=[r.label for r in EVERYDAY_RIGHTS_PACK[:5]],
                label="Your Rules (Everyday Rights Starter Pack)",
            )
            custom_box = gr.Textbox(
                label="Optional Custom Rule",
                placeholder="e.g. I require a full refund within 14 days.",
            )
        with gr.Column():
            file_box = gr.File(
                label="Upload .pdf, .txt, .md, or .html",
                file_types=[".pdf", ".txt", ".md", ".html", ".htm"],
            )
            text_box = gr.Textbox(
                label="Or Paste Terms & Conditions Text",
                lines=7,
                value=SAMPLE_TOS,
            )
    btn = gr.Button("Cross Against My Rules", variant="primary")
    out = gr.Markdown(label="Fracture Map")
    btn.click(run_demo, inputs=[rules_box, custom_box, text_box, file_box], outputs=[out])


if __name__ == "__main__":
    demo.launch()
