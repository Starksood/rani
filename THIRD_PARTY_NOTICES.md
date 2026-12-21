# Third-Party Notices

`Rani` does **not** redistribute any third-party model weights or legal corpora. Users download models directly at runtime under each upstream project's license.

## Optional Runtime Models

- **`MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`** (used by `--engine nli` and `rani ui` bidirectional NLI mode):
  - Hosted on Hugging Face: https://huggingface.co/MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli
  - Upstream license: MIT License (verify before redistributing weights).
- **`text-embedding-nomic-embed-text-v1.5`** (optional Stage 1 local embedding filter via OpenAI-compatible `/v1/embeddings` endpoint such as LM Studio):
  - Upstream license: Apache-2.0 (verify before redistributing weights).

## Benchmark Data Attribution

- Benchmark scripts in `experiments/` reference public legal policy documents from **Open Terms Archive** (`OpenTermsArchive/demo-versions`). Raw downloaded `.md` files are excluded from Git via `.gitignore`; URLs and SHA-256 checksums are recorded in `experiments/real_data/manifest.json`.
