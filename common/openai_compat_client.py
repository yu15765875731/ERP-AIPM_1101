"""Zero-Dependency Standard-Library OpenAI-Compatible / vLLM Client.

Allows external users to connect `Qwen/Qwen3-8B`, `Qwen/Qwen3-32B`, or `DeepSeek-V3.2`
endpoints directly via `OPENAI_API_BASE` and `OPENAI_API_KEY` without installing third-party packages.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


class OpenAICompatClient:
    """Lightweight OpenAI `/v1/chat/completions` client built purely on Python stdlib."""

    def __init__(
        self,
        api_base: str | None = None,
        api_key: str | None = None,
        timeout_sec: float = 25.0,
    ) -> None:
        base = api_base or os.environ.get("OPENAI_API_BASE", "http://127.0.0.1:8000/v1")
        self.api_base = base.rstrip("/")
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.timeout_sec = timeout_sec

    def is_configured(self) -> bool:
        return bool(os.environ.get("OPENAI_API_BASE") or os.environ.get("OPENAI_API_KEY"))

    def chat_json(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> dict[str, Any]:
        payload = {
            "model": model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        req = urllib.request.Request(
            url=f"{self.api_base}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                content = body["choices"][0]["message"]["content"]
                return {"ok": True, "data": json.loads(content), "raw": body}
        except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as exc:
            return {"ok": False, "error": str(exc), "data": None}
