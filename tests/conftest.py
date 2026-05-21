"""Test fixtures: FakeMiMoClient for offline tests."""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest

from constraintsmith.client import ClientConfig, MiMoClient
from constraintsmith.orchestrator import Smith


class FakeMiMoClient(MiMoClient):
    def __init__(self, responder: Callable[[list[dict[str, str]]], str]):
        self.config = ClientConfig(
            api_key="test", base_url="http://test", model="fake", temperature=0.0, seed=42
        )
        self._responder = responder

    def chat(self, messages: list[dict[str, str]], **overrides: object) -> str:  # type: ignore[override]
        return self._responder(messages)


@pytest.fixture
def make_smith():
    def _factory(payload: dict | str) -> Smith:
        text = payload if isinstance(payload, str) else json.dumps(payload)
        client = FakeMiMoClient(responder=lambda _msgs: text)
        return Smith(client=client)

    return _factory
