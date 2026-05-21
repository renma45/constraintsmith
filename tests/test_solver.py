"""Tests for the Z3 renderer / solver."""

from __future__ import annotations

from constraintsmith.solver import solve_spec
from constraintsmith.spec import ConstraintSpec


def _build(payload: dict) -> ConstraintSpec:
    return ConstraintSpec.model_validate(payload)


def test_simple_int_satisfiable():
    spec = _build({
        "variables": [{"name": "x", "type": "int", "domain_min": 0, "domain_max": 100}],
        "constraints": [
            {"type": "compare", "op": "gt",
             "left": {"kind": "var", "name": "x"},
             "right": {"kind": "int", "value": 5}},
            {"type": "compare", "op": "lt",
             "left": {"kind": "var", "name": "x"},
             "right": {"kind": "int", "value": 10}},
        ],
    })
    sol = solve_spec(spec)
    assert sol.status == "sat"
    assert 5 < sol.assignments["x"] < 10


def test_unsatisfiable():
    spec = _build({
        "variables": [{"name": "x", "type": "int"}],
        "constraints": [
            {"type": "compare", "op": "lt",
             "left": {"kind": "var", "name": "x"},
             "right": {"kind": "int", "value": 0}},
            {"type": "compare", "op": "gt",
             "left": {"kind": "var", "name": "x"},
             "right": {"kind": "int", "value": 100}},
        ],
    })
    sol = solve_spec(spec)
    assert sol.status == "unsat"


def test_all_different():
    spec = _build({
        "variables": [
            {"name": "a", "type": "int", "domain_min": 1, "domain_max": 3},
            {"name": "b", "type": "int", "domain_min": 1, "domain_max": 3},
            {"name": "c", "type": "int", "domain_min": 1, "domain_max": 3},
        ],
        "constraints": [
            {"type": "all_different", "variables": ["a", "b", "c"]}
        ],
    })
    sol = solve_spec(spec)
    assert sol.status == "sat"
    vals = {sol.assignments["a"], sol.assignments["b"], sol.assignments["c"]}
    assert vals == {1, 2, 3}


def test_arithmetic_sub():
    spec = _build({
        "variables": [
            {"name": "alice", "type": "int", "domain_min": 1, "domain_max": 4},
            {"name": "bob",   "type": "int", "domain_min": 1, "domain_max": 4},
        ],
        "constraints": [
            {"type": "all_different", "variables": ["alice", "bob"]},
            {"type": "or", "constraints": [
                {"type": "compare", "op": "eq",
                 "left": {"kind": "arith", "op": "sub",
                          "operands": [{"kind": "var", "name": "alice"},
                                       {"kind": "var", "name": "bob"}]},
                 "right": {"kind": "int", "value": 1}},
                {"type": "compare", "op": "eq",
                 "left": {"kind": "arith", "op": "sub",
                          "operands": [{"kind": "var", "name": "bob"},
                                       {"kind": "var", "name": "alice"}]},
                 "right": {"kind": "int", "value": 1}},
            ]},
        ],
    })
    sol = solve_spec(spec)
    assert sol.status == "sat"
    assert abs(sol.assignments["alice"] - sol.assignments["bob"]) == 1


def test_implies():
    spec = _build({
        "variables": [
            {"name": "x", "type": "int", "domain_min": 0, "domain_max": 20},
            {"name": "y", "type": "int", "domain_min": 0, "domain_max": 20},
        ],
        "constraints": [
            {"type": "compare", "op": "ge",
             "left": {"kind": "var", "name": "x"},
             "right": {"kind": "int", "value": 15}},
            {"type": "implies",
             "premise": {"type": "compare", "op": "ge",
                         "left": {"kind": "var", "name": "x"},
                         "right": {"kind": "int", "value": 10}},
             "conclusion": {"type": "compare", "op": "eq",
                            "left": {"kind": "var", "name": "y"},
                            "right": {"kind": "int", "value": 0}}},
        ],
    })
    sol = solve_spec(spec)
    assert sol.status == "sat"
    assert sol.assignments["y"] == 0


def test_bool_variable():
    spec = _build({
        "variables": [{"name": "is_admin", "type": "bool"}],
        "constraints": [
            {"type": "compare", "op": "eq",
             "left": {"kind": "var", "name": "is_admin"},
             "right": {"kind": "bool", "value": True}}
        ],
    })
    sol = solve_spec(spec)
    assert sol.status == "sat"
    assert sol.assignments["is_admin"] is True


def test_real_variable_with_bounds():
    spec = _build({
        "variables": [{"name": "ratio", "type": "real",
                       "domain_min": 0.0, "domain_max": 1.0}],
        "constraints": [
            {"type": "compare", "op": "ge",
             "left": {"kind": "var", "name": "ratio"},
             "right": {"kind": "real", "value": 0.5}}
        ],
    })
    sol = solve_spec(spec)
    assert sol.status == "sat"
    assert 0.5 <= sol.assignments["ratio"] <= 1.0
