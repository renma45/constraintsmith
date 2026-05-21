"""End-to-end: NL problem -> FakeMiMoClient -> spec -> Z3 -> Solution."""

from __future__ import annotations

import json


def test_e2e_seating_puzzle(make_smith):
    """Three friends Alice/Bob/Carol in chairs 1-3, Alice next to Bob, Bob != chair 1."""
    payload = {
        "summary": "Seat Alice, Bob, Carol in chairs 1-3 with adjacency constraints.",
        "variables": [
            {"name": "alice", "type": "int", "domain_min": 1, "domain_max": 3},
            {"name": "bob",   "type": "int", "domain_min": 1, "domain_max": 3},
            {"name": "carol", "type": "int", "domain_min": 1, "domain_max": 3},
        ],
        "constraints": [
            {"type": "all_different", "variables": ["alice", "bob", "carol"]},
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
            {"type": "compare", "op": "ne",
             "left": {"kind": "var", "name": "bob"},
             "right": {"kind": "int", "value": 1}},
        ],
        "reasoning_trace": "Modelled positions as ints 1..3 with all_different and adjacency.",
    }
    smith = make_smith(payload)
    result = smith.solve("Alice next to Bob; Bob not in chair 1; chairs 1-3.")
    assert result.error is None
    assert result.solution is not None
    assert result.solution.status == "sat"
    a, b, c = (result.solution.assignments[k] for k in ("alice", "bob", "carol"))
    assert {a, b, c} == {1, 2, 3}
    assert abs(a - b) == 1
    assert b != 1


def test_e2e_unsat(make_smith):
    payload = {
        "variables": [{"name": "x", "type": "int"}],
        "constraints": [
            {"type": "compare", "op": "lt",
             "left": {"kind": "var", "name": "x"},
             "right": {"kind": "int", "value": 0}},
            {"type": "compare", "op": "gt",
             "left": {"kind": "var", "name": "x"},
             "right": {"kind": "int", "value": 100}},
        ],
    }
    smith = make_smith(payload)
    result = smith.solve("Find x both negative and over 100")
    assert result.solution.status == "unsat"


def test_e2e_invalid_json(make_smith):
    smith = make_smith("definitely not json")
    result = smith.solve("anything")
    assert result.error is not None
    assert "json" in result.error


def test_e2e_schema_violation(make_smith):
    smith = make_smith(json.dumps({"variables": "should be a list"}))
    result = smith.solve("anything")
    assert result.error is not None
    assert "schema" in result.error


def test_e2e_fenced_json_extracted(make_smith):
    payload = {
        "variables": [{"name": "n", "type": "int", "domain_min": 0, "domain_max": 10}],
        "constraints": [
            {"type": "compare", "op": "eq",
             "left": {"kind": "var", "name": "n"},
             "right": {"kind": "int", "value": 7}}
        ],
    }
    raw = "Reasoning step 1, 2, 3.\n\n```json\n" + json.dumps(payload) + "\n```\n"
    smith = make_smith(raw)
    result = smith.solve("anything")
    assert result.error is None
    assert result.solution.status == "sat"
    assert result.solution.assignments["n"] == 7
