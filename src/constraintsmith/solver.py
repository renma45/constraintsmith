"""Translate a ConstraintSpec into Z3, solve, and return the model.

The renderer is deterministic and never executes model output. Any value not
matching the schema fails Pydantic validation upstream and never reaches Z3.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import z3

from constraintsmith.spec import (
    AllDifferentConstraint,
    AndConstraint,
    ArithExpr,
    BoolLit,
    CompareConstraint,
    Constraint,
    ConstraintSpec,
    Expr,
    ImpliesConstraint,
    IntLit,
    NotConstraint,
    OrConstraint,
    RealLit,
    Variable,
    VarRef,
)


class SolverError(RuntimeError):
    """Raised when the spec cannot be rendered or solved."""


@dataclass
class Solution:
    status: str  # "sat" | "unsat" | "unknown"
    assignments: dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    reasoning_trace: str = ""

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "assignments": self.assignments,
            "summary": self.summary,
            "reasoning_trace": self.reasoning_trace,
        }


def _make_var(v: Variable) -> z3.ExprRef:
    if v.type == "int":
        return z3.Int(v.name)
    if v.type == "real":
        return z3.Real(v.name)
    if v.type == "bool":
        return z3.Bool(v.name)
    raise SolverError(f"unknown variable type: {v.type}")


def _expr(e: Expr, env: dict[str, z3.ExprRef]) -> z3.ExprRef:
    if isinstance(e, VarRef):
        if e.name not in env:
            raise SolverError(f"unknown variable referenced in expression: {e.name}")
        return env[e.name]
    if isinstance(e, IntLit):
        return z3.IntVal(e.value)
    if isinstance(e, RealLit):
        return z3.RealVal(e.value)
    if isinstance(e, BoolLit):
        return z3.BoolVal(e.value)
    if isinstance(e, ArithExpr):
        operands = [_expr(o, env) for o in e.operands]
        if e.op == "add":
            return z3.Sum(operands)
        if e.op == "sub":
            # left-to-right subtraction
            head, *rest = operands
            for r in rest:
                head = head - r
            return head
        if e.op == "mul":
            head, *rest = operands
            for r in rest:
                head = head * r
            return head
        raise SolverError(f"unknown arith op: {e.op}")
    raise SolverError(f"unknown expression node: {type(e).__name__}")


def _constraint(c: Constraint, env: dict[str, z3.ExprRef]) -> z3.BoolRef:
    if isinstance(c, CompareConstraint):
        left = _expr(c.left, env)
        right = _expr(c.right, env)
        ops = {
            "eq": lambda a, b: a == b,
            "ne": lambda a, b: a != b,
            "lt": lambda a, b: a < b,
            "le": lambda a, b: a <= b,
            "gt": lambda a, b: a > b,
            "ge": lambda a, b: a >= b,
        }
        return ops[c.op](left, right)
    if isinstance(c, AllDifferentConstraint):
        missing = [n for n in c.variables if n not in env]
        if missing:
            raise SolverError(f"all_different references unknown variables: {missing}")
        return z3.Distinct([env[n] for n in c.variables])
    if isinstance(c, AndConstraint):
        return z3.And([_constraint(sub, env) for sub in c.constraints])
    if isinstance(c, OrConstraint):
        return z3.Or([_constraint(sub, env) for sub in c.constraints])
    if isinstance(c, NotConstraint):
        return z3.Not(_constraint(c.constraint, env))
    if isinstance(c, ImpliesConstraint):
        return z3.Implies(
            _constraint(c.premise, env),
            _constraint(c.conclusion, env),
        )
    raise SolverError(f"unknown constraint node: {type(c).__name__}")


def _model_value(v: Variable, model: z3.ModelRef, sym: z3.ExprRef) -> Any:
    val = model.eval(sym, model_completion=True)
    if v.type == "int":
        return int(val.as_long())
    if v.type == "bool":
        return bool(z3.is_true(val))
    if v.type == "real":
        # z3 returns rationals; coerce to float for JSON friendliness
        if z3.is_rational_value(val):
            return float(val.numerator_as_long()) / float(val.denominator_as_long())
        return float(str(val))
    raise SolverError(f"cannot extract value for type {v.type}")


def solve_spec(spec: ConstraintSpec, timeout_ms: int = 10_000) -> Solution:
    """Render spec to Z3, solve, and return a Solution."""
    env: dict[str, z3.ExprRef] = {}
    for v in spec.variables:
        env[v.name] = _make_var(v)

    solver = z3.Solver()
    solver.set("timeout", timeout_ms)

    # Domain bounds.
    for v in spec.variables:
        if v.type in ("int", "real"):
            sym = env[v.name]
            if v.domain_min is not None:
                solver.add(sym >= v.domain_min)
            if v.domain_max is not None:
                solver.add(sym <= v.domain_max)

    for c in spec.constraints:
        solver.add(_constraint(c, env))

    result = solver.check()
    if result == z3.sat:
        model = solver.model()
        assignments = {
            v.name: _model_value(v, model, env[v.name]) for v in spec.variables
        }
        return Solution(
            status="sat",
            assignments=assignments,
            summary=spec.summary,
            reasoning_trace=spec.reasoning_trace,
        )
    if result == z3.unsat:
        return Solution(
            status="unsat",
            assignments={},
            summary=spec.summary,
            reasoning_trace=spec.reasoning_trace,
        )
    return Solution(
        status="unknown",
        assignments={},
        summary=spec.summary,
        reasoning_trace=spec.reasoning_trace,
    )
