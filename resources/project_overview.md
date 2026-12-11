# Project overview

A checklist for each module in `src/hevy_coach/`: what's done and what's left. `§`
numbers refer to [SPEC.md](SPEC.md), and the layout is in
[resources/modules.drawio](modules.drawio).

Status as of Dec 9: **every module is implemented. 144 unit tests pass, `ty check` is
clean, and `hevy-coach plan` runs end to end on the fixtures (golden files).** Still
to do: a real `--apply` on a throwaway routine, and REPORT.md.

| Module | Layer | Status |
|---|---|---|
| [units.py](../src/hevy_coach/units.py) | shared | ✅ done |
| [models.py](../src/hevy_coach/models.py) | shared | ✅ done |
| [progression/base.py](../src/hevy_coach/progression/base.py) | core | ✅ done |
| [cli.py](../src/hevy_coach/cli.py) | I/O | ✅ done |
| [progression/rpe.py](../src/hevy_coach/progression/rpe.py) | core | ✅ done |
| [client.py](../src/hevy_coach/client.py) | I/O | ✅ done (real PUT not yet tried) |
| [config.py](../src/hevy_coach/config.py) | I/O | ✅ done |
| [history.py](../src/hevy_coach/history.py) | core | ✅ done |
| [progression/bodybuilding.py](../src/hevy_coach/progression/bodybuilding.py) | core | ✅ done |
| [progression/powerlifting.py](../src/hevy_coach/progression/powerlifting.py) | core | ✅ done |
| [planner.py](../src/hevy_coach/planner.py) | core | ✅ done |
| [report.py](../src/hevy_coach/report.py) | I/O | ✅ done |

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
- [x] System test for the CLI dry run, written; needs `HEVY_COACH_ROUTINE` and
      `HEVY_COACH_CONFIG` as well as the key
- [ ] **Run it:** `HEVY_API_KEY=... HEVY_COACH_ROUTINE="<a routine>"
      HEVY_COACH_CONFIG=hevy-coach.toml uv run pytest -m system`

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
- [x] Cite the source in the README

## `progression/bodybuilding.py`: double progression (§8.1)
- [x] Session score (top weight, total reps at that weight) and stall detection
      (`score`, `is_stalled`)
- [x] In order: deload → top of range → +1 rep → no change
- [x] Empty history → unchanged + warning; routine set with no weight (bodyweight) →
      unchanged + warning
- [x] Computed weights (deload, top of range) go through `round_to_plate` once; "+1
      rep" and "no change" keep the routine's weight as it is
- [x] Tests: 16 in `tests/unit/test_bodybuilding.py`: each outcome; deload at
      exactly N stalls, not N−1; a gain resets it; heavier weight beats more reps; set
      count and types kept; ty checks the `Rule` protocol
- [x] Mutation check: making the deload fire after N−1 stalls fails 3 tests
- [ ] Decide: is it right that "+1 rep" keeps an unrounded routine weight? (see SPEC §5)

## `progression/powerlifting.py`: top set + back-offs (§8.2)
- [x] Top set = heaviest working set (ties go to the earlier set): `top_set`
- [x] No RPE, outside the table, or no weight/reps → unchanged + warning naming the
      exercise
- [x] e1RM series (`session_e1rm`, sessions without a usable RPE left out); deload
      after `drop_sessions` strict drops in a row (`is_dropping`)
- [x] Top set from e1RM × `rpe_percent(target)`, rounded; back-offs from the rounded
      top at −`backoff_drop_pct`
- [x] Tests: 18 in `tests/unit/test_powerlifting.py`: the SPEC example (315 × 3 @ 8 →
      315 / 285), another target, RPE 7 and 8.5, deload at exactly N, a rise resets
      it, equal is not a drop, no RPE, outside the table, ties, set types; ty checks
      the `Rule` protocol
- [x] Mutation check: "equal counts as a drop" fails 2 tests; "skip the deload" fails 1

## `planner.py`: build and apply the plan (§9)
- [x] `make_plan()`: settings per exercise → rule by mode → `recent_sessions` →
      `rule.next`
- [x] `apply_plan()`: keep warm-up sets (in place) and `raw`; replace only working
      sets
- [x] Tests: 5 in `tests/unit/test_planner.py`: both fixture routines through the real
      client, before = working sets only, warm-ups and `raw` kept, warm-ups between
      working sets stay in place
- [ ] A mixed-mode routine in the fixtures (e.g. Leg Extension in Squat Day); it is
      covered by the config and report tests only

## `report.py`: output table (§2.3)
- [x] Columns: Exercise / Mode / Before / After / Why; equal sets next to each other are
      grouped, so the powerlifting top set and back-offs show separately
- [x] Header shows `DRY RUN: nothing sent` or `APPLIED`; the mode comes from the
      exercises (`powerlifting + bodybuilding` when mixed)
- [x] Warnings listed after the table, each starting with the exercise name
- [x] Tests: golden files `tests/golden/push_a.txt` and `squat_day.txt` (numbers
      checked by hand); `tests/unit/test_report.py` for formatting

## `cli.py`: entry point (§2)
- [x] `plan --routine NAME [--config PATH] [--apply]`, `--version`
- [x] Exit-code constants
- [x] Tests: version, defaults, `--routine` required
- [x] Read `HEVY_API_KEY` from the environment; if missing → exit 2
- [x] Wire config → client → planner → report (reads the newest 30 workouts)
- [x] Routine not found or not in the config → exit 3 (the Hevy case lists the
      routine names it found)
- [x] Map `ConfigError` → 1 and `HevyAPIError` → 2, as one stderr line with no
      traceback
- [x] `--apply`: exactly one `put_routine`; print `APPLIED` only after it succeeds
- [x] Tests: golden output for both modes; dry run sends no PUT; `--apply` sends one
      PUT with 65 lb in kg; a failed PUT prints nothing and exits 2; every exit code;
      the key is never printed
- [x] Ran the installed `hevy-coach` command: no key → exit 2, unknown routine → exit 3
- [ ] **Try `--apply` once on a throwaway copy of a routine in Hevy** (not my real one)

---

## Using it on my real routines
- [x] `hevy-coach.toml` (gitignored) drafted from my recorded routines; titles checked
      against Hevy
- [x] Found: my v2 routines use Hevy rep ranges (`reps: null`), which the planner
      skips. Decision: no rep-range support in the planner. Instead,
      `scripts/make_fixed_rep_routines.py` copies routines with a fixed target per
      set (range → its start)
- [x] Script tests: 6 in `tests/unit/test_fixed_rep_routines.py`, including "every
      set of my recorded v2 routines gets a target"
- [x] Offline check: converted v3 routines + my recorded workouts → no rep-target
      warnings left; config points at Push v3 / Pull v3 / Legs v3
- [x] Ran the script with `--create`. The first try was HTTP 400 (exercise `title` not
      allowed on write); fixed in the script and in `--apply`'s PUT body. The re-run
      created Push v3, Pull v3 and Legs v3 (Dec 11)
- [x] Back-off sets: bodybuilding now judges only the heaviest set and shifts every set
      together (SPEC §8.1). Offline on my v3 routines, most exercises now progress
      (e.g. Lat Pulldown 8 → 9 @ 200/190/180)
- [x] Mutation check: "judge the last set" fails 6 tests; "flatten back-offs" fails 1
- [ ] Bodyweight sets logged as 0 lb are treated as weighted at 0 lb

## Write-up and submission
- [x] PROPOSAL.md (Nov 5)
- [x] SPEC.md
- [x] CHECKPOINT.md written
- [ ] **Commit and push CHECKPOINT.md, the SPEC.md URL fix, AI_Log.md, CLAUDE.md and
      this file**
- [x] README.md: install, API key setup, an example config, one example per mode,
      and the source of the RPE chart; its TOML loads and its examples match the
      golden files (checked)
- [ ] Check the README's install line works from GitHub once pushed, in a fresh
      folder
- [ ] AI_Log.md: fill in the **TODO (me)** entries; keep it up to date
- [ ] REPORT.md (2–3 pages): what's done and what's left, two design decisions, the AI
      log plus one AI mistake, what I did
- [ ] Demo dry run against my real account; be ready to explain every line
- [ ] Final check: `uv run pytest` and `uv run ty check` clean on a fresh clone

### Deadlines
| By | Milestone |
|----|-----------|
| ~~Nov 23~~ | fixtures, client, history, config (**overdue**) |
| ~~Nov 26~~ | rpe ✅, bodybuilding ✅, powerlifting ✅ (both Dec 9) |
| ~~Dec 3~~ | planner ✅, report ✅, cli ✅, golden tests ✅, README ✅ (all Dec 9) |
| Dec 10, 1:30 pm | repository + REPORT.md; demo in class |
