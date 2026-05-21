"""OpenAI-compatible client wrapper for MiMo endpoints.

Speaks the OpenAI Chat Completions API. Works with vLLM, SGLang, llama.cpp
server, or any hosted MiMo endpoint.

Environment:
- ``MIMO_API_KEY`` (default: ``sk-no-key-required``)
- ``MIMO_BASE_URL`` (default: ``http://localhost:8000/v1``)
- ``MIMO_MODEL`` (default: ``XiaomiMiMo/MiMo-7B-RL``)
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from openai import OpenAI

DEFAULT_BASE_URL = "http://localhost:8000/v1"
DEFAULT_MODEL = "XiaomiMiMo/MiMo-7B-RL"


@dataclass
class ClientConfig:
    api_key: str
    base_url: str
    model: str
    temperature: float = 0.0
    seed: int | None = 42
    max_tokens: int = 4096

    @classmethod
    def from_env(cls, **overrides: Any) -> ClientConfig:
        cfg = {
            "api_key": os.getenv("MIMO_API_KEY", "sk-no-key-required"),
            "base_url": os.getenv("MIMO_BASE_URL", DEFAULT_BASE_URL),
            "model": os.getenv("MIMO_MODEL", DEFAULT_MODEL),
        }
        cfg.update({k: v for k, v in overrides.items() if v is not None})
        return cls(**cfg)


class MiMoClient:
    def __init__(self, config: ClientConfig | None = None) -> None:
        self.config = config or ClientConfig.from_env()
        self._client = OpenAI(api_key=self.config.api_key, base_url=self.config.base_url)

    def chat(self, messages: list[dict[str, str]], **overrides: Any) -> str:
        params: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }
        if self.config.seed is not None:
            params["seed"] = self.config.seed
        params.update(overrides)
        response = self._client.chat.completions.create(**params)
        return response.choices[0].message.content or ""
