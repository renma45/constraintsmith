"""Constraint specification: a typed AST safe to render to Z3.

We never let the model emit Python code. The model emits structured JSON that
we validate with Pydantic, then translate to Z3 calls in our own code. This
makes the pipeline auditable and prevents arbitrary code execution.
"""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, field_validator

# ---- Variables ---------------------------------------------------------------

VariableType = Literal["int", "bool", "real"]


class Variable(BaseModel):
    name: str
    type: VariableType
    domain_min: float | None = None  # for int/real, optional inclusive lower bound
    domain_max: float | None = None  # inclusive upper bound

    @field_validator("name")
    @classmethod
    def _name_is_identifier(cls, v: str) -> str:
        if not v.isidentifier():
            raise ValueError(f"variable name must be a Python identifier: {v!r}")
        return v


# ---- Expressions -------------------------------------------------------------

Comparison = Literal["eq", "ne", "lt", "le", "gt", "ge"]
ArithOp = Literal["add", "sub", "mul"]


class VarRef(BaseModel):
    kind: Literal["var"] = "var"
    name: str


class IntLit(BaseModel):
    kind: Literal["int"] = "int"
    value: int


class BoolLit(BaseModel):
    kind: Literal["bool"] = "bool"
    value: bool


class RealLit(BaseModel):
    kind: Literal["real"] = "real"
    value: float


class ArithExpr(BaseModel):
    kind: Literal["arith"] = "arith"
    op: ArithOp
    operands: list[Expr] = Field(min_length=2)


Expr = Annotated[
    Union[VarRef, IntLit, BoolLit, RealLit, "ArithExpr"],
    Field(discriminator="kind"),
]

ArithExpr.model_rebuild()


# ---- Constraints -------------------------------------------------------------

ConstraintType = Literal["compare", "all_different", "and", "or", "not", "implies"]


class CompareConstraint(BaseModel):
    type: Literal["compare"] = "compare"
    op: Comparison
    left: Expr
    right: Expr
    rationale: str = ""


class AllDifferentConstraint(BaseModel):
    type: Literal["all_different"] = "all_different"
    variables: list[str] = Field(min_length=2)
    rationale: str = ""


class AndConstraint(BaseModel):
    type: Literal["and"] = "and"
    constraints: list[Constraint] = Field(min_length=1)
    rationale: str = ""


class OrConstraint(BaseModel):
    type: Literal["or"] = "or"
    constraints: list[Constraint] = Field(min_length=1)
    rationale: str = ""


class NotConstraint(BaseModel):
    type: Literal["not"] = "not"
    constraint: Constraint
    rationale: str = ""


class ImpliesConstraint(BaseModel):
    type: Literal["implies"] = "implies"
    premise: Constraint
    conclusion: Constraint
    rationale: str = ""


Constraint = Annotated[
    CompareConstraint | AllDifferentConstraint | AndConstraint | OrConstraint | NotConstraint | ImpliesConstraint,
    Field(discriminator="type"),
]

AndConstraint.model_rebuild()
OrConstraint.model_rebuild()
NotConstraint.model_rebuild()
ImpliesConstraint.model_rebuild()


# ---- Top-level spec ----------------------------------------------------------


class ConstraintSpec(BaseModel):
    """A complete problem statement in structured form."""

    summary: str = ""
    variables: list[Variable] = Field(default_factory=list)
    constraints: list[Constraint] = Field(default_factory=list)
    reasoning_trace: str = ""

    @field_validator("variables")
    @classmethod
    def _unique_names(cls, v: list[Variable]) -> list[Variable]:
        names = [var.name for var in v]
        if len(names) != len(set(names)):
            raise ValueError("variable names must be unique")
        return v
