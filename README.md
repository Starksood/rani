# Rani — *diff* for meaning.

**Private · Open Source · Local**

> **Stop pretending you read the fine print.**  
> Drop any **Terms & Conditions, lease, policy, or financial document**. Rani checks it against **your rules** on your own computer — skips everything harmless, and shows you **only the exact clauses that hurt you**, word for word.
>
> *No cloud. No account. One click wipes the session.*

---

## Quickstart

### Zero-dependency core & CLI

```bash
pip install -e .
# or without installing:
PYTHONPATH=src python3 -m rani.cli --help
```

```bash
rani pin my_life.md --topic personal_rights   # confirms & pins facts with byte-range receipts
rani cross service_tos.pdf --engine nli       # surfaces only contradicting clauses
rani verify                                   # re-hashes sources; fails loudly on 1-byte tamper
rani dissolve service_tos.pdf                 # wipes plaintext, leaves content-free salted digest
rani status                                   # shows pinned facts, active crossings, dissolved seals
```

### Local Browser Drop-Zone (`rani ui`)

```bash
pip install -e ".[all]"   # optional: torch, transformers, sentencepiece, protobuf, pypdf
rani ui                   # opens locally at http://127.0.0.1:8765
```

Supports `.pdf`, `.txt`, `.md`, `.html`, pasted text, a built-in predatory ToS sample, the 10-rule **Everyday Rights Starter Pack**, side-by-side verbatim Fracture Map with receipts, and one-click **Dissolve Session**.

---

## How Truth Is Calculated

Rani **never decides who is morally or legally "right."** It checks one thing: *does Clause B contradict Rule A — and can we prove both quotes came verbatim from the original files?*

1. **Fingerprint the bytes:** Every file is split into clauses with exact line numbers, byte offsets, and a `SHA-256` hash. Editing even one byte causes `rani verify` to fail with exit code `2`.
2. **Silence unrelated clauses (Stage 1):** A fast local embedding model filters out everything not about the same topic (`delta_t = 0`).
3. **Bidirectional contradiction check (Stage 2):** A dedicated NLI cross-encoder (`MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`, not a chatty LLM) scores **both directions** (`clause → rule` and `rule → clause`) and takes the **minimum** contradiction probability.
4. **Receipts, never verdicts — and clean collapse:** Surviving hits appear side by side, word for word. `dissolve()` permanently removes plaintext for that crossing and leaves only a salted `SHA-256` digest.

---

## Architecture

- `src/rani/kernel.py` — Pure, zero-dependency, wall-clock-free relational-time core (`Consciousness`, `pair_key`, `EncounterHorizon`, `RaniUniverse`).
- `src/rani/ingest.py` — Deterministic UTF-8 byte-range splitter + HTML & optional PDF extraction + `verify_span()`.
- `src/rani/store.py` — Private local Life Graph store (`~/.rani/graph.json`), salted SHA-256 receipts, isolated `dissolve_crossing()`.
- `src/rani/starter_pack.py` — 10-rule Everyday Rights Starter Pack (specific, falsifiable rules).
- `src/rani/semantic.py` — Zero-dependency OpenAI-compatible embeddings client.
- `src/rani/nli.py` — Optional bidirectional DeBERTa NLI verifier (Apple Silicon MPS / CPU).
- `src/rani/two_stage.py` — Two-stage embedding filter + swappable judge pipeline.
- `src/rani/frontier.py` — N-node `rani_cross()` priority-queue fracture map.
- `src/rani/calibration.py` — Strictly pair-isolated Self/Observer Brier calibration.
- `src/rani/sleep.py` — Clock-free self-splitting sleep consolidation (`past × now`).
- `src/rani/narrative.py` — Relational-time narrative adapter.
- `src/rani/ui.py` & `src/rani/web/index.html` — Zero-cloud localhost drop-zone UI.
- `src/rani/cli.py` — `rani pin | cross | dissolve | verify | status | ui`.

---

## Verified Benchmarks

- **Unit & CLI E2E suite** (`PYTHONPATH=src python3 -m unittest discover -s tests -v`): **`13/13` passed** (includes no-wall-clock AST check, 1-byte tamper exit code `2`, isolated `dissolve()`, sleep anti-collapse, HTML extraction, Starter Pack invariants).
- **24-clause balanced Open Terms Archive gold set** (`experiments/bench_nli_scaled.py`, bidirectional DeBERTa NLI on MPS): **`12/12` TP, `0` FP, `12/12` TN, `0` FN (`F1 = 1.0000` at threshold `0.50`)** in `5.81s`.
- **Blind 5-document holdout** (`experiments/bench_holdout_5docs.py`, 10-rule Starter Pack across 5 untouched Open Terms Archive documents, `9,650` real pairs in `29.2s`):
  - **`98.59%`** filtered silently in Stage 1 (`9,514 / 9,650` pairs dropped).
  - **`4` total flags** surfaced (`0.04%`), including exact hits on unilateral assignment (`buffer_developer_terms.md` L206, `p=0.998`) and legal-retention exceptions (`open_collective_privacy_policy.md` L99, `p=0.990`), plus 2 mild false positives (`github_privacy_policy.md` L31, `buffer_privacy_policy.md` L132).

*Honest note:* Core CLI and `verify()` are zero-dependency; `nli` and `pdf` modes use optional third-party libraries/weights downloaded at runtime under their upstream licenses (see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)).

---

## License

**FSL-1.1-ALv2** — source-available. Free to inspect, run locally, modify, and use for any non-competing purpose; converts to **Apache-2.0** two years after release. See [`LICENSE.md`](LICENSE.md).
