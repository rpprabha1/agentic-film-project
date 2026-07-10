"""Thin wrapper over the local Ollama REST API.

Own copy for this stage (Rule 2/3 in CLAUDE.md: stages don't import each
other's code). Identical to stages/01-script-story/src/ollama_client.py --
see the ARCHITECTURE.md entry on the Ollama generation backend decision for
why this exists per-stage rather than shared, and when it should move to
shared/.

Model is configurable via the OLLAMA_MODEL env var so upgrading to a
stronger model later is a config change, not a code change.
"""
from __future__ import annotations

import os

import requests

DEFAULT_MODEL = "llama3.2:3b"
DEFAULT_HOST = "http://localhost:11434"


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, model: str | None = None, host: str | None = None, timeout: int = 300):
        self.model = model or os.environ.get("OLLAMA_MODEL", DEFAULT_MODEL)
        self.host = host or os.environ.get("OLLAMA_HOST", DEFAULT_HOST)
        self.timeout = timeout

    def generate(self, prompt: str, system: str | None = None, format_json: bool = False) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
        }
        if system:
            payload["system"] = system
        if format_json:
            payload["format"] = "json"

        try:
            response = requests.post(f"{self.host}/api/generate", json=payload, timeout=self.timeout)
        except requests.RequestException as exc:
            raise OllamaError(f"Failed to reach Ollama at {self.host}: {exc}") from exc

        if response.status_code != 200:
            raise OllamaError(f"Ollama returned HTTP {response.status_code}: {response.text}")

        data = response.json()
        if "response" not in data:
            raise OllamaError(f"Unexpected Ollama response shape: {data}")
        return data["response"]
