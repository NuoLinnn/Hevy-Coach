# Project overview

A checklist for each module in `src/hevy_coach/`: what's done and what's left. `§`
numbers refer to [SPEC.md](SPEC.md), and the layout is in
[resources/modules.drawio](modules.drawio).

Status as of Nov 24: **92 unit tests pass, the system tests pass with my key, `ty
check` is clean, and 5 functions are still stubs.**

| Module | Layer | Status |
|---|---|---|
| [units.py](../src/hevy_coach/units.py) | shared | ✅ done |
| [models.py](../src/hevy_coach/models.py) | shared | ✅ done |
| [progression/base.py](../src/hevy_coach/progression/base.py) | core | ✅ done |
| [cli.py](../src/hevy_coach/cli.py) | I/O | 🟡 parsing done, `plan` not wired |
| [progression/rpe.py](../src/hevy_coach/progression/rpe.py) | core | ✅ done |
| [client.py](../src/hevy_coach/client.py) | I/O | ✅ done (real PUT not yet tried) |
| [config.py](../src/hevy_coach/config.py) | I/O | ✅ done |
| [history.py](../src/hevy_coach/history.py) | core | ✅ done |
| [progression/bodybuilding.py](../src/hevy_coach/progression/bodybuilding.py) | core | ⬜ stub |
| [progression/powerlifting.py](../src/hevy_coach/progression/powerlifting.py) | core | ⬜ stub |
| [planner.py](../src/hevy_coach/planner.py) | core | ⬜ stub |
| [report.py](../src/hevy_coach/report.py) | I/O | ⬜ stub |

Suggested order: **fixtures → client → history → config → rpe → bodybuilding →
powerlifting → planner → report → cli**. Each step needs only the steps before it.

---

## Packaging and setup
- [x] `pyproject.toml`: hatchling, `src/` layout, `hevy-coach` script, httpx; dev
      group with pytest, pytest-httpx and ty
- [x] `.gitignore` (ignores the personal `hevy-coach.toml`)
- [x] `uv sync`, `uv build`, and the wheel contains every module + `py.typed`
- [x] `ty check` is clean
- [x] `hevy-coach.example.toml` with both modes and an override, copied from SPEC §3
      (a test checks that it loads)
- [ ] Check the install from GitHub in a fresh folder:
      `uv pip install git+https://github.com/NuoLinnn/Hevy-Coach`

## Tests and fixtures
- [x] Split into `tests/unit/` (offline, the default) and `tests/system/` (real API,
      `-m system`)
- [x] Unit tests can't reach the network: an autouse `httpx_mock` fixture; checked by
      a probe test that failed with "No response can be found"
- [x] Synthetic API fixtures: `routines_page1`, `workouts_page1`, `workouts_page2`
      (every weight a whole 5 lb; see `tests/fixtures/README.md`)
- [x] `tests/factories.py`: `ws`, `sets`, `warmup`, `session`, `workout` builders in lb
- [x] `tests/unit/test_fixtures.py`: checks the fixtures themselves
- [x] System tests: live routines and workouts have every key the fixtures use, newest
      first, pages don't overlap, a bad key is rejected
- [x] `scripts/record_fixtures.py`: GET only; replaces ids and blanks notes
- [x] Ran `scripts/record_fixtures.py` with my key (Nov 24)
- [x] Ran `uv run pytest -m system` with my key: passes. Every key the fixtures use
      exists in the live GET responses
- [ ] Compare `recorded/` with the synthetic files by hand (values, set types, nulls,
      anything the live data has that the fixtures don't)
- [ ] Fix the fixtures and SPEC §6 where the real API differs (**AI log:** record it as
      an AI mistake)
- [ ] Decide whether to commit `recorded/`: it's cleaned, but check it by eye first
- [ ] Rule-test histories (plateau, progression, e1RM drop, no RPE): write them in the
      rule tests using `tests/factories.py`
- [ ] System test for the CLI dry run (currently skipped until `cli.py` is done)

## `units.py`: kg↔lb and plate rounding (§5) ✅
- [x] `kg_to_lb` rounds to 0.1 lb
- [x] `lb_to_kg` keeps full precision
- [x] `round_to_plate` sends ties up and rejects an increment ≤ 0
- [x] Tests: rounding examples, ties, bad increment, round trip for every 0.5 lb
      step up to 1500 lb
- [ ] Re-check the round trip against what Hevy actually stores (open question,
      §12)

## `models.py`: data types (§4) ✅
- [x] `WorkSet` (with `is_working`), `Session`, `Workout`, `RoutineExercise`,
      `Routine`
- [x] `BodybuildingSettings`, `PowerliftingSettings`, `Settings`, `RoutineConfig`
      (`settings_for`), `Config`
- [x] `Prescription`, `ExercisePlan`, `Plan`
- [x] Tests: warm-up check, override lookup, mode on the class
- [ ] Add fields if the recorded fixtures show something needed (e.g. rest times
      kept in `raw`)

## `client.py`: Hevy API (§6)
- [x] `HevyAPIError`, constructor with an injectable `httpx.Client`
- [x] `get_routines()`: read pages until `page_count`; parse into `Routine`
- [x] `get_workouts(limit)`: newest first, stop once `limit` is reached
- [x] Parse JSON into models, converting kg → lb **here only**; an unknown set type or
      a missing field → "unexpected response"
- [x] `put_routine()`: send back every `raw` field except the server-owned ones (`id`,
      `index`, `created_at`, `updated_at`); an unchanged set is sent back exactly as
      Hevy gave it; changed sets are converted lb → kg
- [x] Errors: 401/403 → "check HEVY_API_KEY … Hevy Pro"; 429 → retry once after 2 s;
      timeout; network; other HTTP errors name the status
- [x] Tests: 16 in `tests/unit/test_client.py`, all passing; `xfail` marks removed
- [ ] **Try a real PUT** on a throwaway copy of a routine (not my real one): does
      Hevy accept the body? Are `folder_id`, `rest_seconds` and `superset_id` kept?
      Which fields does it reject? Then confirm `READ_ONLY_KEYS`
- [ ] Add a system test for `get_routines`/`get_workouts` through `HevyClient`, not
      only raw httpx

## `history.py`: recent sessions (§7)
- [x] `recent_sessions()`: match on `exercise_template_id` across all workouts,
      newest first, drop warm-ups, skip sessions left empty, respect `lookback`
- [x] Tests: 7 in `tests/unit/test_history.py`, all passing; `xfail` removed. One test
      runs the fixture workouts through `HevyClient` → `recent_sessions`

## `config.py`: TOML loading (§3)
- [x] `ConfigError`, `load_config` signature
- [x] Read with `tomllib`; a missing file or invalid TOML → `ConfigError`
- [x] Resolve settings in order: exercise override → routine → `[defaults]` → built-in
- [x] A per-exercise override can switch the mode (keys for the old mode are not
      inherited; shared keys are)
- [x] Validate every value against the §3.1 table; an unknown key or section, an
      unknown mode, a key for the other mode, or a missing required key →
      `ConfigError` naming the key and where it is
- [x] Default `backoff_reps` to `target_reps`; whole numbers become floats where
      the setting is a float
- [x] Tests: 30 in `tests/unit/test_config.py`: the example file, precedence,
      defaults, mode switch, and 21 error cases

## `progression/base.py`: Rule protocol (§8) ✅
- [x] Generic `Rule[S]` protocol with `next(current, history, settings)`

## `progression/rpe.py`: RPE table (§8.2)
- [x] `e1rm()` = weight / `rpe_percent`
- [x] Table replaced with the RTS chart I supplied, cited from LiftVault (in `rpe.py`
      and SPEC §8.2); the AI's from-memory values were dropped
- [x] `rpe_percent()`: 2-D lookup, reps 1–11 × RPE 7–10; a half RPE averages the two
      rows around it; `ValueError` outside the table
- [x] `target_reps` in the config widened from 1–8 to 1–11 to match the table
- [x] Tests: 16 in `tests/unit/test_rpe.py`: chart cells, half RPEs, a check that rows
      fall and columns rise (catches typos), out of range, `e1rm`
- [ ] Compare `RPE_TABLE` with the LiftVault page cell by cell (the 74% for both
      4 and 5 reps @ 7 looks odd; check it's in the source)
- [ ] Cite the source in the README

## `progression/bodybuilding.py`: double progression (§8.1)
- [ ] Session score (top weight, total reps at that weight) and stall detection
- [ ] In order: deload → top of range → +1 rep → no change
- [ ] Empty history → unchanged + warning
- [ ] Every result weight goes through `round_to_plate` once
- [ ] Tests: each outcome; deload at exactly N stalls, not N−1; only some sets at
      the top of the range → +1 rep

## `progression/powerlifting.py`: top set + back-offs (§8.2)
- [ ] Top set = heaviest working set (ties go to the earlier set)
- [ ] No RPE, or outside the table → unchanged + warning
- [ ] e1RM series; deload after `drop_sessions` drops in a row
- [ ] Top set from e1RM × `rpe_percent(target)`; back-offs at −`backoff_drop_pct`
- [ ] Tests: the worked example (315 × 3 @ 8 → 315 / 285), deload at exactly N,
      missing RPE

## `planner.py`: build and apply the plan (§9)
- [ ] `make_plan()`: settings per exercise → rule by mode → `recent_sessions` →
      `rule.next`
- [ ] `apply_plan()`: keep warm-up sets and `raw`; replace only working sets; keep
      the set count
- [ ] Tests: mixed-mode routine, warm-ups kept, an exercise with a warning stays
      unchanged

## `report.py`: output table (§2.3)
- [ ] Columns: Exercise / Mode / Before / After / Why; powerlifting shows the top set
      and back-offs separately
- [ ] Header shows `DRY RUN: nothing sent` or `APPLIED`
- [ ] Warnings listed after the table
- [ ] Tests: golden files in `tests/golden/`

## `cli.py`: entry point (§2)
- [x] `plan --routine NAME [--config PATH] [--apply]`, `--version`
- [x] Exit-code constants
- [x] Tests: version, defaults, `--routine` required
- [ ] Read `HEVY_API_KEY` from the environment; if missing → exit 2
- [ ] Wire config → client → planner → report
- [ ] Routine not found or not in the config → exit 3
- [ ] Map `ConfigError` → 1 and `HevyAPIError` → 2, as one stderr line with no
      traceback
- [ ] `--apply`: exactly one `put_routine`; print `APPLIED` only after it succeeds
- [ ] Tests: end to end on fixtures for both modes; dry run sends no PUT

---

## Write-up and submission
- [x] PROPOSAL.md (Nov 5)
- [x] SPEC.md
- [x] CHECKPOINT.md written
- [ ] **Commit and push CHECKPOINT.md, the SPEC.md URL fix, AI_Log.md, CLAUDE.md and
      this file**
- [ ] README.md: install, API key setup, an example config, one example per mode,
      and the source of the RPE chart
- [ ] AI_Log.md: fill in the **TODO (me)** entries; keep it up to date
- [ ] REPORT.md (2–3 pages): what's done and what's left, two design decisions, the AI
      log plus one AI mistake, what I did
- [ ] Demo dry run against my real account; be ready to explain every line
- [ ] Final check: `uv run pytest` and `uv run ty check` clean on a fresh clone

### Deadlines
| By | Milestone |
|----|-----------|
| ~~Nov 23~~ | fixtures, client, history, config (**overdue**) |
| Nov 26 | rpe, bodybuilding, powerlifting |
| Dec 3 | planner, report, cli, golden tests, README |
| Dec 10, 1:30 pm | repository + REPORT.md; demo in class |
