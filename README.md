# constraintsmith

Natural-language to **Z3 SMT solver**, powered by **Xiaomi MiMo** reasoning models.

`constraintsmith` reads a problem written in plain English, translates it into
a structured constraint specification, and hands that specification to Z3 to
get a verified solution. The model never produces executable Python — it
emits JSON in a strict schema that we render to Z3 ourselves. The result is
**LLM ergonomics with formal-solver guarantees**.

[![CI](https://github.com/renma45/constraintsmith/actions/workflows/ci.yml/badge.svg)](https://github.com/renma45/constraintsmith/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

## Why this exists

LLMs are wonderful at parsing fuzzy human language but unreliable at
multi-variable arithmetic and combinatorial search. SMT solvers like Z3 are
the opposite: brutally precise, lousy at understanding intent.

`constraintsmith` puts the right tool on the right job. MiMo handles the
*modelling* step (variable choice, domain bounds, constraint extraction). Z3
handles the *solving* step (search, propagation, decision). The seam between
them is a typed schema, not free-form code, so the pipeline is auditable and
safe.

## Why MiMo

Constraint modelling is a reasoning task that maps cleanly to MiMo's training
profile (MATH, GSM8K, code generation): figure out which entities become
variables, what types they have, what bounds apply, and which clauses are
constraints versus context. Larger general-purpose chat models can do the same
work, but they over-spend on capabilities (creative writing, multi-turn
dialogue) that constraint modelling does not need.

## Install

```bash
pip install -e ".[dev]"
```

Python 3.11+. Z3 is pulled automatically via `z3-solver`.

## Configure

`constraintsmith` speaks the OpenAI Chat Completions API. Works with vLLM,
SGLang, llama.cpp server, or any hosted MiMo endpoint:

```bash
export MIMO_BASE_URL="http://localhost:8000/v1"
export MIMO_MODEL="XiaomiMiMo/MiMo-7B-RL"
export MIMO_API_KEY="sk-no-key-required"
```

## Usage

```bash
# inline problem
constraintsmith "Alice, Bob, and Carol sit in chairs 1-3. Alice is next to Bob. Bob is not in chair 1."

# from file
constraintsmith --file problem.txt

# pipe stdin
echo "x is a positive integer below 100, x squared is at most 50" | constraintsmith

# JSON output for scripting
constraintsmith --file problem.txt --json
```

## What you get back

For a satisfiable problem:

```text
╭─ problem ────────────────────────────────────────────────────────╮
│ Seat Alice, Bob, Carol in chairs 1-3 with adjacency constraint.  │
╰──────────────────────────────────────────────────────────────────╯
╭─ reasoning ──────────────────────────────────────────────────────╮
│ Modelled positions as ints 1..3 with all_different and adjacency │
│ via |alice - bob| == 1.                                          │
╰──────────────────────────────────────────────────────────────────╯
   variables
┏━━━━━━━┳━━━━━━┳━━━━━━━━┓
┃ name  ┃ type ┃ domain ┃
┡━━━━━━━╇━━━━━━╇━━━━━━━━┩
│ alice │ int  │ [1, 3] │
│ bob   │ int  │ [1, 3] │
│ carol │ int  │ [1, 3] │
└───────┴──────┴────────┘

   solution
┏━━━━━━━━━━┳━━━━━━━┓
┃ variable ┃ value ┃
┡━━━━━━━━━━╇━━━━━━━┩
│ alice    │ 3     │
│ bob      │ 2     │
│ carol    │ 1     │
└──────────┴───────┘
```

Verified by Z3, not hallucinated.

## Schema (the contract between MiMo and Z3)

Variables are typed (`int`, `bool`, `real`) with optional domain bounds.
Constraints form a small, explicit AST:

- `compare` — `eq`, `ne`, `lt`, `le`, `gt`, `ge` on two expressions
- `all_different` — handy shortcut for assignment puzzles
- `and`, `or`, `not`, `implies` — logical combinators
- Expressions are variables, `int`/`bool`/`real` literals, or `arith`
  combinations using `add`, `sub`, `mul`

The schema is intentionally narrow. Anything outside it must be *modelled
explicitly* (e.g. `|a - b| == 1` becomes an `or` over two subtractions).
That keeps every step auditable.

## Safety

`constraintsmith` never `eval`s model output. The schema is validated by
Pydantic; any field outside the discriminated unions fails closed. Z3 is
called with explicit Python wrappers. There is no path from a model response
to arbitrary code execution.

## Determinism

Every model call uses `temperature=0` and a fixed `seed`. Z3 itself is
deterministic for a given input. Same problem in, same solution out — across
runs, machines, and CI.

## Use cases

- Logic and seating puzzles ("Zebra puzzle"-style, scheduling)
- Resource allocation with hard constraints
- Sudoku-style assignment problems from a paragraph of rules
- Quick formal checks of "is the following set of conditions even satisfiable?"
- Educational tool for teaching constraint programming via natural language

## Development

```bash
pip install -e ".[dev]"
pytest -ra
ruff check src tests
```

The unit and end-to-end suites run offline against a `FakeMiMoClient`, so CI
does not depend on a live model. Z3 itself is exercised end-to-end.

## Roadmap

- [ ] `min`/`max`/`abs` syntactic sugar in the schema
- [ ] Quantifiers (`forall`, `exists`) for finite domains
- [ ] Optimisation objectives (`minimize`, `maximize`)
- [ ] Multi-solution enumeration ("show me all solutions")
- [ ] Visual constraint graph rendering
- [ ] Multi-language problem parsing (es, zh, id)

## License

MIT — see [LICENSE](LICENSE).

## Acknowledgements

- [XiaomiMiMo](https://huggingface.co/XiaomiMiMo) for the MiMo reasoning model family
- [Z3](https://github.com/Z3Prover/z3) by Microsoft Research
- The `openai`, `click`, `rich`, and `pydantic` libraries
