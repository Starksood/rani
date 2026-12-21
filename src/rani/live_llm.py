"""rani.live_llm — Zero-dependency OpenAI-compatible adapter for LM Studio / local LLMs.

Pins temperature=0.0 (avoiding Fireweed's historical temperature=0.7 drift bug).
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Dict, List, Optional


DEFAULT_BASE_URL = os.environ.get("RANI_LLM_BASE_URL", "http://127.0.0.1:1234/v1")


def list_models(base_url: str = DEFAULT_BASE_URL, timeout: float = 5.0) -> List[str]:
    url = f"{base_url.rstrip('/')}/models"
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return [m["id"] for m in data.get("data", []) if "id" in m]


def chat_completion(
    *,
    model: str,
    system: str,
    user: str,
    base_url: str = DEFAULT_BASE_URL,
    temperature: float = 0.0,
    max_tokens: int = 120,
    timeout: float = 60.0,
) -> str:
    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()
