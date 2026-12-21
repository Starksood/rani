---
title: Rani — diff for meaning
emoji: ⚖️
colorFrom: gray
colorTo: red
sdk: gradio
sdk_version: 5.9.1
app_file: app.py
pinned: false
license: other
---

# Rani — *diff* for meaning.

**Stop pretending you read the fine print.**  
Paste any **Terms & Conditions, lease, policy, or financial document** (or upload a `.pdf`, `.txt`, `.md`, `.html`). Rani checks it against your selected rules using bidirectional NLI (`MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`), skips everything harmless, and shows **only the exact contradicting clauses**, word for word.

- **Privacy note:** This Hugging Face Space is a public zero-install demo. For sensitive leases, financial notices, or private documents, run Rani **locally** (`rani ui`): https://github.com/Starksood/rani
- **License:** `FSL-1.1-ALv2` (source-available; converts to Apache-2.0 after 2 years).
