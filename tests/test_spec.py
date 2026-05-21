"""Tests for ConstraintSpec validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from constraintsmith.spec import ConstraintSpec, Variable


def test_unique_variable_names_required():
    with pytest.raises(ValidationError):
        ConstraintSpec(
            variables=[
                Variable(name="x", type="int"),
                Variable(name="x", type="int"),
            ],
        )


def test_variable_name_must_be_identifier():
    with pytest.raises(ValidationError):
        Variable(name="not a name", type="int")


def test_minimal_spec_validates():
    spec = ConstraintSpec(
        summary="trivial",
        variables=[Variable(name="x", type="int", domain_min=0, domain_max=10)],
        constraints=[],
        reasoning_trace="empty",
    )
    assert spec.variables[0].name == "x"


def test_full_compare_constraint_validates():
    payload = {
        "summary": "x > 5",
        "variables": [{"name": "x", "type": "int"}],
        "constraints": [
            {
                "type": "compare",
                "op": "gt",
                "left": {"kind": "var", "name": "x"},
                "right": {"kind": "int", "value": 5},
                "rationale": "constraint",
            }
        ],
    }
    spec = ConstraintSpec.model_validate(payload)
    assert spec.constraints[0].op == "gt"


def test_unknown_constraint_type_rejected():
    payload = {
        "variables": [{"name": "x", "type": "int"}],
        "constraints": [{"type": "wat", "op": "eq"}],
    }
    with pytest.raises(ValidationError):
        ConstraintSpec.model_validate(payload)
