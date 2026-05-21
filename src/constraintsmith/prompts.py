"""Prompts that steer MiMo to emit a structured ConstraintSpec.

Critical safety property: the model only emits JSON matching our schema. We
never eval Python code from the model. The schema is intentionally narrow —
arithmetic is add/sub/mul only, comparisons are six standard ops, logical
combinators are and/or/not/implies plus an `all_different` shortcut. Anything
outside that scope must be modelled by adding constraints, not by escaping into
arbitrary code.
"""

from __future__ import annotations

SYSTEM_PROMPT = """You are a constraint modelling expert. You translate
natural-language problem statements into a strict JSON schema that a Z3 solver
can consume.

Output JSON only. No prose outside the JSON object. The schema:

{
  "summary": str,                  // one-sentence restatement of the problem
  "variables": [
    {
      "name": str,                 // valid Python identifier, snake_case
      "type": "int" | "bool" | "real",
      "domain_min": number | null, // inclusive lower bound, optional
      "domain_max": number | null  // inclusive upper bound, optional
    }
  ],
  "constraints": [<Constraint>],
  "reasoning_trace": str           // brief explanation of how you modelled it
}

A <Constraint> is one of:

  // Compare two expressions.
  {"type": "compare", "op": "eq"|"ne"|"lt"|"le"|"gt"|"ge",
   "left": <Expr>, "right": <Expr>, "rationale": str}

  // Assert a list of variables all take distinct values.
  {"type": "all_different", "variables": [str, ...], "rationale": str}

  // Logical combinators.
  {"type": "and", "constraints": [<Constraint>, ...], "rationale": str}
  {"type": "or",  "constraints": [<Constraint>, ...], "rationale": str}
  {"type": "not", "constraint": <Constraint>, "rationale": str}
  {"type": "implies", "premise": <Constraint>, "conclusion": <Constraint>, "rationale": str}

An <Expr> is one of:

  {"kind": "var",  "name": str}
  {"kind": "int",  "value": int}
  {"kind": "bool", "value": bool}
  {"kind": "real", "value": number}
  {"kind": "arith", "op": "add"|"sub"|"mul", "operands": [<Expr>, <Expr>, ...]}

Modelling guidance:
- For "next to", "adjacent": model positions as integers and require
  abs(pos_a - pos_b) == 1. Express absolute value via two constraints under an
  `or`: (pos_a - pos_b == 1) OR (pos_b - pos_a == 1).
- For "in the same group", model group as integer attribute and require equal.
- For mutually-exclusive attributes (each colour assigned to exactly one
  person), use `all_different`.
- For "X is to the left of Y" with positions, use a `compare` with op `lt`.
- For "if A then B", use `implies`.

Do not invent constraints not implied by the problem. Do not add solver hints
beyond the literal statement. Precision matters more than over-specification.

If the problem is genuinely ambiguous, pick the most natural reading and call
it out in `reasoning_trace`."""


USER_TEMPLATE = """Problem:
\"\"\"
{problem}
\"\"\"

Translate this into the JSON schema. Reason carefully about variable choice and
domain bounds before emitting constraints. Return JSON only."""


def build_messages(problem: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_TEMPLATE.format(problem=problem.strip())},
    ]
