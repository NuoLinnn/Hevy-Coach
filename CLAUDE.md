# hevy-coach

EC602 final project (Track 2). Project docs live in `resources/`.
resources/SPEC.md is the source of truth. If the code and the spec
disagree, say so instead of silently changing either one.

## AI log

resources/AI_Log.md is graded. At the end of every task that writes code or docs, add a short
entry above the comment template at the bottom:

- **Used for:** what was asked
- **Checked:** only what was actually verified (commands run and their results). Do not
  claim the user checked anything. Leave a **TODO (me)** for the user's own checks.
- **Changed / rejected:** anything the user changed, overrode or turned down

When the AI gets something wrong (a wrong value, a spec mismatch, a failing assumption),
also add it to "Places where the AI was wrong", with how it was found.

## Commands (run in WSL, from the repository root)

- `uv sync`: install
- `uv run pytest`: unit tests, offline; HTTP is always mocked (`tests/unit/conftest.py`)
- `uv run pytest -m system`: system tests against the real API (needs `HEVY_API_KEY`;
  GET only, never PUT)
- `uv run python scripts/record_fixtures.py`: save real responses, cleaned, into
  `tests/fixtures/api/recorded/`
- Tests marked `xfail(strict=True)` wait for a stub module. Remove the mark once the
  module is implemented.
- `uv run ty check`: type check, must stay clean
