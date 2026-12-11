# hevy-coach

**hevy-coach** reads your recent workouts from [Hevy](https://www.hevyapp.com/) and
works out the next target weights and reps for each exercise in a routine. It has two
training modes:

- **bodybuilding:** double progression within a rep range, with a deload when you
  stall.
- **powerlifting:** an RPE-based top set plus back-off sets, with a deload when your
  estimated 1RM keeps falling.

By default it only **prints** the plan. With `--apply` it updates the routine in Hevy,
so your next session shows the new targets. Every weight you see and configure is in
**pounds**.

EC602 Fall 2026 final project (Track 2), by Nuo Lin. The full specification is in
[resources/SPEC.md](resources/SPEC.md).

## Requirements

- **Hevy Pro.** The Hevy API is only available on Pro accounts.
- A Hevy API key, from Hevy → Settings → Developer.
- Python 3.12 or newer, and [uv](https://docs.astral.sh/uv/).

## Install

```bash
uv pip install git+https://github.com/NuoLinnn/Hevy-Coach
```

Or, to work on it from a clone:

```bash
git clone https://github.com/NuoLinnn/Hevy-Coach
cd Hevy-Coach
uv sync
```

When working from a clone, put `uv run` before each command below, e.g.
`uv run hevy-coach plan ...`.

## Set up

**1. Give it your API key** through an environment variable. It is never read from
the config file and never printed.

```bash
export HEVY_API_KEY=your-key-here
```

**2. Write a config file.** Copy the example and edit it:

```bash
cp hevy-coach.example.toml hevy-coach.toml
```

Each section under `routines` is a Hevy routine title. Each section under `exercises`
is a Hevy exercise title. Both must be spelled exactly as they appear in the app.

```toml
[defaults]
plate_increment_lb = 5      # round every planned weight to a multiple of this
lookback_sessions = 6       # how many recent sessions of each exercise to read

[routines."Push A"]
mode = "bodybuilding"
rep_min = 8
rep_max = 12
increment_lb = 5            # added when you reach the top of the rep range
stall_sessions = 3          # deload after this many sessions with no progress
deload_pct = 10

[routines."Push A".exercises."Lateral Raise (Dumbbell)"]
rep_min = 12                # override any setting for one exercise
rep_max = 15

[routines."Squat Day"]
mode = "powerlifting"
target_reps = 3
target_rpe = 8              # next top set: 3 reps @ RPE 8
backoff_drop_pct = 10       # back-off sets 10% lighter than the top set
backoff_reps = 3
drop_sessions = 2           # deload after this many e1RM drops in a row
deload_pct = 10

[routines."Squat Day".exercises."Leg Extension (Machine)"]
mode = "bodybuilding"       # an exercise can use the other mode
rep_min = 10
rep_max = 15
```

**If your routines use Hevy rep ranges** (e.g. "8–12" on a set), note that hevy-coach
plans from a fixed rep target per set and skips sets that only have a range. This
script copies routines into new ones with a fixed target (each range becomes its start,
8–12 → 8). Everything else is copied unchanged, and the original routines are never
touched. It's a dry run unless you add `--create`.

```bash
HEVY_API_KEY=... uv run python scripts/make_fixed_rep_routines.py \
  --copy "Push v2" "Push v3" --copy "Pull v2" "Pull v3" [--create]
```

Then use the new names in your config.

**Back-off sets are fine.** Bodybuilding mode judges only your heaviest set, and it
moves every set by the same step, so 8 @ 200 / 190 / 180 lb becomes 8 @ 205 / 195 /
185 lb at the top of the range.

Every setting, its default and its allowed values are listed in
[SPEC §3.1](resources/SPEC.md#31-settings). A typo or an out-of-range value is an error
that names the setting, so nothing is silently ignored.

## Use

```bash
hevy-coach plan --routine "Push A"            # dry run: print the plan only
hevy-coach plan --routine "Push A" --apply    # also update the routine in Hevy
hevy-coach plan --routine "Push A" --config path/to/hevy-coach.toml
```

### Example: bodybuilding

```
Routine: Push A (bodybuilding)                                         DRY RUN: nothing sent
Exercise                        Mode          Before           After            Why
Bench Press (Barbell)           bodybuilding  3 × 10 @ 185 lb  3 × 11 @ 185 lb  +1 rep
Incline Bench Press (Dumbbell)  bodybuilding  3 × 12 @ 60 lb   3 × 8 @ 65 lb    top of range
Lateral Raise (Dumbbell)        bodybuilding  3 × 15 @ 20 lb   3 × 15 @ 20 lb   no change

warning: Lateral Raise (Dumbbell): no sessions found in the last 6 workouts; left unchanged
```

- **Bench:** the last session was 10/10/9. The heaviest set (the first 185 × 10) hit the
  target of 10, so the target goes up one rep. The 9 on the last set doesn't matter.
- **Incline:** all three sets reached 12, the top of the range, so the weight goes up
  5 lb and the reps go back to 8.
- **Lateral Raise:** it has no history, so it is left alone with a warning.

### Example: powerlifting

```
Routine: Squat Day (powerlifting)                                                      DRY RUN: nothing sent
Exercise         Mode          Before                          After                           Why
Squat (Barbell)  powerlifting  1 × 3 @ 315 lb, 3 × 3 @ 285 lb  1 × 3 @ 315 lb, 3 × 3 @ 285 lb  e1RM 384.1 lb
```

The last top set was 315 lb × 3 @ RPE 8. The RPE chart gives 3 @ 8 = 82% of 1RM, so the
estimated 1RM is 315 / 0.82 = 384.1 lb. The target of 3 @ 8 is therefore 384.1 × 0.82 =
315 lb, and the back-offs are 10% lighter: 283.5, rounded to 285 lb.

Both examples are the exact output for the test data in `tests/fixtures/`. They are
checked by the golden files in `tests/golden/`.

### Before your first `--apply`

`--apply` **replaces the whole routine** in Hevy. Only the target weights and reps of
working sets change; warm-ups, rest times and notes are sent back as they were. Try it
first on a copy of a routine. In Hevy, duplicate the routine, add the copy to your
config, and run `--apply` on the copy.

## How the rules work

**Bodybuilding.** These are checked in order, and the first one that applies wins:

Only your **heaviest set** is judged, against the routine's heaviest set. Any change
then moves **every** set by the same step, so back-off sets keep their gap.

1. **Deload:** if the last `stall_sessions` sessions each did no better than the one
   before (heavier weight first, then more reps), drop every set by `deload_pct` and
   go back to `rep_min`.
2. **Top of range:** if your heaviest set reached `rep_max`, add `increment_lb` to every
   set and go back to `rep_min`.
3. **+1 rep:** if your heaviest set reached its target, add one rep to every set.
4. Otherwise, **no change**.

**Powerlifting.**

1. Estimate your 1RM from the last top set (its weight, reps and RPE).
2. The next top set is that e1RM × the chart's percentage for `target_reps` @
   `target_rpe`. The back-off sets are `backoff_drop_pct` lighter.
3. If the e1RM fell `drop_sessions` times in a row, everything is also reduced by
   `deload_pct`.
4. A top set with no RPE logged is left unchanged, with a warning.

**RPE chart.** RTS RPE to %1RM chart, reps 1–11 at RPE 7–10, from
[LiftVault's RTS General Intermediate program](https://liftvault.com/programs/powerlifting/rts-general-intermediate-program-spreadsheet/).
A half RPE (e.g. 8.5) uses the average of the two rows around it.

Every planned weight is rounded to the nearest multiple of `plate_increment_lb`, and a
tie rounds up (137.5 → 140).

## Exit codes

| Code | Meaning |
|---|---|
| 0 | success (warnings, if any, were printed) |
| 1 | configuration error (missing file, invalid TOML, unknown or bad setting) |
| 2 | API error (missing or rejected key, network, unexpected response) |
| 3 | routine not in the config, or not found in Hevy |

Errors print one line to stderr: `hevy-coach: error: <message>`.

## Development

```bash
uv sync                    # install with the dev tools
uv run pytest              # unit tests: offline, every HTTP request is mocked
uv run ty check            # type check
```

**System tests** call the real Hevy API with your key. They only send GET requests and
never change your account.

```bash
HEVY_API_KEY=... uv run pytest -m system
HEVY_API_KEY=... HEVY_COACH_ROUTINE="Push A" HEVY_COACH_CONFIG=hevy-coach.toml \
  uv run pytest -m system   # also runs a live dry run of the command
```

Other useful commands:

- `uv run python scripts/record_fixtures.py` saves your real API responses, with ids
  and notes removed, to `tests/fixtures/api/recorded/`.
- `UPDATE_GOLDEN=1 uv run pytest` regenerates `tests/golden/` after an intended change
  to the output. Check the diff by hand before committing.

### Layout

```
src/hevy_coach/
  cli.py  config.py  client.py  report.py      # I/O: terminal, file, Hevy API
  models.py  units.py                          # shared types; kg <-> lb, rounding
  history.py  planner.py                       # pure logic
  progression/  base.py  bodybuilding.py  powerlifting.py  rpe.py
tests/
  unit/     # offline (the default)
  system/   # real API, opt-in with -m system
  fixtures/ golden/ factories.py
resources/  # SPEC.md, the module diagram, project notes, AI log
```

Only `client.py` ever sees kilograms: Hevy stores kg, so weights are converted once when
they are read and once when they are written.
