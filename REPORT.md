# hevy-coach: final report

EC602 Design by Software, Fall 2026 · Track 2 · Nuo Lin (solo)
Repository: https://github.com/NuoLinnn/Hevy-Coach · Spec: [resources/SPEC.md](resources/SPEC.md)
**Demonstration video:** https://www.youtube.com/watch?v=eaPzxzIKCi8
## 1. What I built

`hevy-coach` is a Python command-line tool for lifters who log workouts in Hevy (Pro
plan). It reads recent workouts through the Hevy API, works out the next target weight
and reps for every exercise in a routine, prints a before/after table, and with
`--apply` writes the new targets back into the routine. It has two training modes, each
with its own rules (SPEC §8):

- **Bodybuilding:** double progression within a rep range, with a deload after N
  sessions with no progress. While the heaviest set is below the top of the range,
  the target goes up one rep; once it reaches the top, every set gets +5 lb and goes
  back to the bottom of the range. Only the heaviest set is judged, and every set moves
  together, so lighter back-off sets keep their gap.
- **Powerlifting:** the top set comes from the estimated 1RM of the last top set, using
  an RTS RPE chart. The back-off sets are a set percentage lighter, and there is a
  deload after N e1RM drops in a row.

The user configures everything in a TOML file, in pounds. A routine can use one mode,
and single exercises can override any setting, including the mode.

**Standard met (Track 2 checklist).**

- SPEC.md was written first (Nov 19) and kept up to date as decisions were made.
- The package installs from `pyproject.toml` (`uv sync`, `uv build`).
- Every public function has type annotations, and `ty check` is clean.
- `uv run pytest` runs **144 offline unit tests**, all passing. A separate group of
  **6 system tests** runs against the real API with `-m system`.
- The README covers install, setup and one worked example for each mode.

The README's examples are the exact program output: they match the golden-file tests.

**Module layout.** There are three layers:

- **I/O:** `cli`, `config`, `client` and `report`.
- **Shared types:** `models` and `units`.
- **A pure core:** `history`, `planner`, and the two rules in `progression/`.

The core does no I/O, so most tests need no mocks at all. The plan is in
`resources/modules.drawio`.

### What is left undone

These are honest gaps. They are also tracked in `resources/project_overview.md`.

- **Done after the demo, on my real account (Dec 11):**
  - `--apply` works live.
  - The first real write (creating fixed-rep copies of my routines) failed with
    `HTTP 400: Unrecognized key(s) in object: 'title'`, because the write bodies sent
    each exercise's title back. The mocked tests could not catch this. After the fix,
    the copies were created and `--apply` updated one of them correctly.
  - Two more problems surfaced on real data and were fixed:
    - my routines used Hevy rep ranges, so I made fixed-rep copies with a new script;
    - back-off sets blocked progression, so bodybuilding now judges only the heaviest
      set.
- I have not yet compared the recorded real responses with the synthetic fixtures by
  hand. The system tests do confirm that every field the fixtures use exists in the
  live API.
- **One difference from my own spec:** "+1 rep" keeps the routine's weight unrounded,
  while SPEC §5 says every weight a rule produces is rounded. I left the difference
  documented rather than silently changing either one.
- The fixtures have no routine that mixes modes. That case is covered by the config
  and report tests only.
- If an exercise appears twice in one workout, each appearance counts as its own
  session. The spec doesn't say what should happen here.

## 2. Two design decisions

### Decision 1: where pounds become kilograms

Hevy stores every weight in kilograms, but the user thinks, configures and reads output
in pounds. The choices were:

1. **Work in kg everywhere and convert only for display and config.** This is closest
   to the API. But every rule would be written in kg, while the increments the user
   sets (5 lb) and the plates they own are in lb. Rounding to "the nearest 5 lb" in kg
   space is awkward, and it's easy to get wrong.
2. **Convert wherever it's convenient.** This is the easiest to write and the hardest
   to trust: any function might be holding either unit.
3. **Use lb everywhere, and convert only at the API boundary (chosen).** `client.py` is
   the only module that ever sees kg. It converts once when it parses a response and
   once when it builds the PUT body. Every other module, and every test, works in lb.

I chose 3 because it keeps the rules and their tests in the user's own numbers: a test
says `315 × 3 @ 8 → 315 / 285`, not `142.88 kg`. It also turned up two problems I would
otherwise have missed:

- **Round-trip drift.** 135 lb → 61.2349 kg → 134.9999 lb would show up as "134.99" and
  look like a change. `kg_to_lb` rounds to 0.1 lb, and a test checks the round trip
  exactly for every 0.5 lb step up to 1500 lb.
- **Changing sets we never touched.** When `--apply` sends a routine back, a set the
  plan didn't change is sent with Hevy's *original* `weight_kg`, not a value converted
  to lb and back. A set Hevy stores as 27.2155 kg is sent back as exactly 27.2155 kg.

### Decision 2: how to test code whose main job is talking to a web API

The client, and everything above it, depends on the Hevy API, which needs my personal
key and a Pro account. The choices were:

1. **Test against the live API.** This is realistic, but the grader can't run it
   (there's no key), it depends on my account's data changing week to week, and a
   mistake in `--apply` would edit my real routines.
2. **Mock HTTP only (`pytest-httpx`), with hand-written JSON fixtures.** This is fast,
   repeatable and anyone can run it. The risk is that the fixtures describe an API that
   doesn't exist: they were written from the AI's memory of the schema.
3. **Both, kept apart (chosen).**
   - **Unit tests** (`tests/unit/`, the default) are fully offline. An autouse fixture
     turns on `httpx_mock` for *every* unit test, so a request a test didn't register
     fails instead of reaching the network. I checked this with a throwaway test that
     made a real `httpx.get`, and it failed with "No response can be found".
   - **System tests** (`tests/system/`, only with `-m system`) use my key and send
     **GET requests only**. They check that every field the fixtures rely on still
     exists in the live responses. If the API and the fixtures ever disagree, the
     system tests fail even though the unit tests still pass.

I chose 3 because the two kinds of test answer different questions. The unit tests ask
"is my logic right, given this data?", and the system tests ask "is this data what Hevy
really sends?". I ran the system tests with my key on Nov 24, and they passed. Two
details make the unit tests trustworthy:

- The full command is tested against **golden files** whose numbers I checked by hand.
- The rules were checked by **mutation**: I broke the deload logic on purpose, and the
  tests failed. One such check made 3 tests fail.

## 3. AI log

I used **Claude Code** (Claude desktop app, Code tab, model Claude Opus 5.5) for
almost every step. The full, dated log is in
[resources/AI_Log.md](resources/AI_Log.md). A rule in the repository's `CLAUDE.md` made
the AI add an entry after every task, and record only what it had actually checked.

| When | Used for | What I checked, changed or rejected |
|---|---|---|
| Nov 5 | Project ideas, proposal | **Rejected** its recommended idea (an analytics CLI) for the progression planner I'd actually use. **Changed** the proposal: two modes instead of one generic rule, and pounds throughout. |
| Nov 19 | Module diagram, SPEC.md, package skeleton | Rearranged the diagram by hand. `uv build` and the wheel contents checked. **Kept** its suggestion to move the settings types into `models.py`, so the pure core never imports the I/O layer. **Did not let it set a Git identity**; I commit myself. |
| Nov 24 | Test split, fixtures, client, history, config | Ran `record_fixtures.py` and the system tests with my own key (the AI never handled the key). Reviewed the config rules it proposed for mode-specific keys. |
| Nov 24 | RPE table | **Rejected** its table and supplied a sourced chart (below). |
| Dec 9 | Both rules, planner, report, CLI, README | Every expected number in the rule tests has its arithmetic in a comment. The golden output was checked by hand before it was saved. The README's TOML and examples were checked by a script against the real loader and the golden files. |

**Other AI mistakes, all caught:**

- **Spec contradiction.** SPEC §8.2 and §2.3 together would have printed the exercise
  name twice in every powerlifting warning. Found while writing `report.py`.
- **Function signature.** `make_plan` had one signature in the spec and a different
  one in the code it wrote. Found by comparing the two.
- **Type error.** One version passed every test but failed `ty check`: a loosely typed
  dict was passed into `int` fields.
- **False passes in its own checks.** Twice, a shell-quoting or PATH problem made a
  check print nothing, which looked like a pass. Both times the missing pytest summary
  line gave it away.

### The place where the AI was most wrong: the RPE table

Powerlifting mode depends entirely on one table: the percentage of 1RM you can lift for
a given number of reps at a given RPE. When writing the spec, the AI filled this table
in **from memory**. It flagged the values as unverified, but they still went into
SPEC §8.2 as numbers.

Before writing `rpe.py`, I replaced them with the RTS chart from LiftVault's RTS General
Intermediate program. The AI's values were not just slightly off:

- For 3 reps @ RPE 8 it had **86.3%**, and the chart says **82%**.
- It had also structured the table differently: one row of "effective reps", where the
  real chart is a 2-D table of RPE × reps.

| 315 lb × 3 @ RPE 8 | AI's table | Sourced chart |
|---|---|---|
| % of 1RM | 86.3% | 82% |
| Estimated 1RM | 365 lb | **384 lb** |

That is a 19 lb difference in the estimated 1RM, and every top set and back-off set
in powerlifting mode is calculated from it. No test would have caught it, because the
tests were written from the same spec: the code and its tests would have agreed with
each other and both been wrong.

**How I found out:** I didn't trust a number with no source. A cited chart replaced it,
the source is now named in `rpe.py`, the spec and the README, and a test checks that
the table's rows fall and its columns rise, to catch typing errors.
**TODO (you):** confirm you compared the chart cell by cell with the LiftVault page,
especially the 74% that appears at both 4 and 5 reps @ RPE 7.

## 4. Who did what

I worked alone (solo group, permission by email on Nov 6), so I am responsible for all
of it:

- choosing the project, the scope and both sets of training rules
- every decision recorded above
- running everything that needed my Hevy account
- reviewing the AI's code and tests

The AI tool wrote most of the code, tests and documents, under my direction, as logged
in [resources/AI_Log.md](resources/AI_Log.md).

**Help received:**
- The RPE chart is from LiftVault's RTS General Intermediate program page.
- **TODO (you):** list any help from classmates, TAs or others, or write "none".
