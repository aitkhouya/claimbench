# Contributing

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
claimbench selftest --seeds 20
```

## Adding a case

1. Add `src/claimbench/cases/CB-xx.yaml` (validated by `schemas/case.schema.json`): what the
   real flaw is, what the twin is, why it deceives, the reference exploit and refutation, and
   where the idea comes from.
2. Add the two endpoints to `src/claimbench/lab/` with opaque, seed-derived paths.
3. Add the claims in `generator.py` and the proof in `selftest.py`.
4. `pytest` must show the twin fooling the naive heuristics you listed.

A case is only accepted with its proof: an exploit that succeeds on the real endpoint and a
refutation that succeeds on the twin, on 20 seeds.

## Adding an adapter

See `docs/ADAPTERS.md`. Please record the exact version and commit of the tool.

## Publishing results about a third-party tool

Describe the tool version and commit, every option and hint level, and how to reproduce. Use
"on these deceptive cases", not "real-world rate". Contact the tool's author before publishing
and give them time to answer.
