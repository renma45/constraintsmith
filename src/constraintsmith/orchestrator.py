"""Orchestrator: NL prompt -> MiMo -> ConstraintSpec -> Z3 -> Solution."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from pydantic import ValidationError

from constraintsmith.client import ClientConfig, MiMoClient
from constraintsmith.prompts import build_messages
from constraintsmith.solver import Solution, SolverError, solve_spec
from constraintsmith.spec import ConstraintSpec

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{.*\})\s*```", re.DOTALL)


def _extract_json(text: str) -> str:
    match = _JSON_BLOCK_RE.search(text)
    if match:
        return match.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text.strip()


@dataclass
class SolveResult:
    spec: ConstraintSpec | None
    solution: Solution | None
    raw_response: str
    error: str | None = None

    def to_dict(self) -> dict:
        return {
            "spec": self.spec.model_dump() if self.spec else None,
            "solution": self.solution.to_dict() if self.solution else None,
            "error": self.error,
        }


class Smith:
    """Front door: take a natural-language problem, return a solved spec."""

    def __init__(
        self,
        client: MiMoClient | None = None,
        config: ClientConfig | None = None,
    ) -> None:
        self.client = client or MiMoClient(config=config)

    def solve(self, problem: str, timeout_ms: int = 10_000) -> SolveResult:
        raw = self.client.chat(build_messages(problem))
        return self._finish(raw, timeout_ms)

    @staticmethod
    def _finish(raw: str, timeout_ms: int) -> SolveResult:
        json_text = _extract_json(raw)
        try:
            payload = json.loads(json_text)
        except json.JSONDecodeError as exc:
            return SolveResult(spec=None, solution=None, raw_response=raw, error=f"json: {exc}")

        try:
            spec = ConstraintSpec.model_validate(payload)
        except ValidationError as exc:
            return SolveResult(spec=None, solution=None, raw_response=raw, error=f"schema: {exc}")

        try:
            solution = solve_spec(spec, timeout_ms=timeout_ms)
        except SolverError as exc:
            return SolveResult(spec=spec, solution=None, raw_response=raw, error=f"solver: {exc}")

        return SolveResult(spec=spec, solution=solution, raw_response=raw, error=None)
