# Contributing

    python -m venv .venv && . .venv/bin/activate
    pip install -e ".[dev,api,mcp,openai,postgres]"
    pytest && ruff check . && mypy && copilot eval

The pgvector tests need a database: `docker compose --profile postgres up -d postgres`, then set
`COPILOT_TEST_DSN=postgresql://postgres@localhost:5432/postgres`.

## Add a rule

1. Add a function with `@rule(...)` in `src/compliance_copilot/rules/`. Do not name controls in
   it. Return nothing when a value is only known at plan time.
2. Add a test with one case that fires and one that does not.
3. Add the case to `evals/data/corpus/vulnerable` and `expected.json`.
4. List the acceptable controls in `evals/data/mapping.json`.
5. If there is one well-known fix, add it to `fixes/templates.py`, with a caution if it can break
   something.
6. Run `copilot eval`. Use `--record` only for an intended change, and explain it in the commit.

## Update the catalog

Download the files listed in `scripts/build_catalog.py`, run the script, and review the diff.
