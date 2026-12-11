# AI log

A short record of how I used AI tools on this project: what the tool did, what I
checked, and what I changed or rejected. The REPORT.md AI section is built from this
log.

**Tool:** Claude Code (Claude desktop app, Code tab), model Claude Opus 5.5, unless an
entry says otherwise.

Entries marked **TODO (me)** still need my own note on what I checked by hand.

## Places where the AI was wrong (candidates for the report)

- **Nov 19: inconsistent spec.** The AI wrote `make_plan(..., config: Config)` in
  SPEC.md, then gave it a `RoutineConfig` when writing the skeleton. The spec and the
  code disagreed until the spec was changed to match. Found by comparing the code with
  SPEC.md §9.
- **Nov 19: RPE table from memory.** The AI wrote RTS RPE percentages into SPEC §8.2
  from memory, without a source. It flagged them as unverified itself.
  - On Nov 24 I replaced them with the chart from LiftVault's RTS General Intermediate
    program. The AI's values don't match it. For 3 reps @ RPE 8, the AI had 86.3% and
    the chart has 82%. With the AI's table, a 315 × 3 @ 8 top set gives an e1RM of
    365 lb; with the chart it's 384 lb.
  - The AI's table also had a different structure: one row of "effective reps", where
    the chart is a 2-D table.
  - Found by: supplying a sourced chart, not trusting the AI's numbers.
- **Nov 19 → Dec 9: SPEC contradicted itself.** The AI wrote §8.2 with the exercise
  name inside powerlifting warnings, and §2.3 with every warning line starting with the
  exercise name. Followed literally, the output would read `warning: Squat (Barbell):
  Squat (Barbell): top set has no RPE logged`. Found while writing `report.py`, and
  fixed in both sections.
- **Nov 19 → Dec 10: fixtures assumed one fixed rep target per set.** The AI's
  synthetic fixtures give every routine set a number in `reps`. My real routines mostly
  use Hevy's **rep ranges** instead: `"reps": null` plus `"rep_range": {"start": 8,
  "end": 12}`.
  - The client ignores `rep_range`, so the bodybuilding rule sees no rep target. On my
    real data, 9 exercises across Push v2, Pull v2 and Legs v2 get "no weight or rep
    target in the routine; left unchanged".
  - The system tests did not catch it. They check that every key in the *fixtures*
    exists in the live API, not that the fixtures cover every key the live API sends.
  - Found by: drafting my own `hevy-coach.toml` and dry-running it offline against my
    recorded responses.
- **Nov 24 → Dec 11: write bodies sent the exercise `title`.** The AI's PUT body (and
  later the POST body in `make_fixed_rep_routines.py`) sent each exercise back
  "unchanged", including `title`. Hevy rejects that: `HTTP 400: Unrecognized key(s)
  in object: 'title'` (once per exercise).
  - The mocked unit tests passed, because the mock accepts any body.
  - `--apply` would have failed the same way.
  - Found by: my first real `--create`. Nothing was created, because the script stops
    at the first error.
- **Nov 19: Hevy API schema from memory.** The endpoint names, field names (such as
  `weight_kg` and `page_count`) and the PUT body format were written without reading the
  docs. **TODO (me):** check against https://api.hevyapp.com/docs and a recorded
  response.

## Log

### Nov 5: choosing the project
- **Used for:** brainstorming Track 2 ideas built around Hevy.
- **AI suggested:** three ideas. It recommended an analytics CLI (#1), with a typed API
  client (#2) under it.
- **Rejected:** the recommendation. I chose #3 (a progression planner), because it's
  the one I would actually use.

### Nov 5: proposal
- **Used for:** drafting PROPOSAL.md.
- **Changed:**
  - I asked for two training modes (bodybuilding and powerlifting), each with its own
    rules, in place of the generic linear rule.
  - I asked for every weight to be in pounds.
  - I filled in my name and the date of the solo-permission email.
- **Learned:** I asked why the community Hevy MCP (TypeScript) can't meet the
  `pyproject.toml` requirement. Answer: TypeScript packages use `package.json` and
  npm, not uv or pip. So the project is a separate Python package that calls the
  Hevy REST API directly.

### Nov 19: module diagram
- **Used for:** a draw.io diagram of the planned modules (`resources/modules.drawio`).
- **Checked:** the AI checked that the XML parses. It did not check the layout.
- **Changed:** I rearranged the layout by hand in draw.io.

### Nov 19: SPEC.md
- **Used for:** writing the full spec from the proposal and the diagram.
- **Checked:**
  - **TODO (me):** read through the rules in §8, and the worked example (315 × 3 @ 8 →
    315 lb top set, 285 lb back-offs).
  - Still open: the RPE values and the API schema (see the section above).

### Nov 19: package skeleton
- **Used for:** pyproject.toml, typed stubs for every module, `units.py`, `models.py`,
  and the first 18 tests.
- **Checked:**
  - Commands run: `uv sync`, `uv run pytest` (18 passed), `uv run ty check` (clean),
    `uv build`, and a listing of the wheel's contents.
  - **TODO (me):** read `units.py` and `models.py` line by line, so I can explain
    them at the demo.
- **Design choice, kept:** the AI moved the settings types from `config.py` to
  `models.py`, so the pure core never imports the I/O layer.
- **Rejected:** the AI tried to commit, but Git had no author set. I committed it
  myself instead of letting the AI set a Git identity.

### Nov 19: checkpoint write-up
- **Used for:** CHECKPOINT.md and the checkpoint email text.
- **Checked:** **TODO (me):** what I edited before sending.

### Nov 24: AI log and project overview
- **Used for:** creating AI_Log.md (backfilled from Nov 5–19), a CLAUDE.md that tells
  Claude to keep the log up to date, and project_overview.md (a checklist for each
  module).
- **Checked:** "done" in the overview was based on commands that were run: `grep`
  for `NotImplementedError` (11 stubs left) and `uv run pytest` (18 passed).
- **Changed / rejected:** **TODO (me)**

### Nov 24: fixtures and the unit/system split
- **Used for:**
  - Splitting the tests into `tests/unit/` (HTTP always mocked) and `tests/system/`
    (real API, opt-in with `-m system`).
  - Writing synthetic API fixtures and `tests/factories.py`.
  - Client and history tests written before the code (`xfail` until implemented).
  - System tests that compare the live API shape with the fixtures.
  - `scripts/record_fixtures.py`.
- **Checked:**
  - `uv run pytest`: 23 passed, 17 xfailed.
  - `pytest -m system` without a key: all skipped.
  - `ty check`: clean.
  - A throwaway probe test that calls `httpx.get` for real **failed** with "No response
    can be found", which shows unit tests can't reach the network. The probe was
    deleted afterwards.
- **Not checked:** the fixture shape still comes from the AI's memory of the API (see
  the section at the top). The recording script and the system tests have never run
  against the real API, because the AI does not handle my API key. **TODO (me):** run
  both.
- **Changed / rejected:** **TODO (me)**

### Nov 24: client.py
- **Used for:** implementing `HevyClient`: pagination, JSON → models (kg → lb), the
  PUT body, and error handling.
- **Me, before this:**
  - Ran `record_fixtures.py` and `pytest -m system` with my key; both passed.
  - The GET field names the fixtures use are confirmed; the hand comparison of
    `recorded/` is still to do.
- **Decisions the AI made, to review:**
  - **Server-owned fields dropped from the PUT body:** `id`, `index`, `created_at`
    and `updated_at` (`READ_ONLY_KEYS`). This is a guess, because the PUT schema is
    unconfirmed. SPEC §6 is updated to match.
  - **An unchanged set is sent back with Hevy's exact `weight_kg`**, so it doesn't
    drift through lb and back.
  - **`get_workouts` also sorts by `start_time`**, in case the API's order ever
    changes.
- **Checked:**
  - Removed the `xfail` marks. All 10 original client tests passed, plus 6 new ones:
    unchanged sets are sent back as-is, read-only keys are dropped, timeout, HTTP 500,
    and an unknown set type.
  - Full suite: 39 passed, 6 xfailed (history). `ty check` is clean.
- **Not checked:** a real PUT. **TODO (me):** try it on a throwaway copy of a routine.
- **Changed / rejected:** **TODO (me)**

### Nov 24: history.py
- **Used for:** implementing `recent_sessions` (SPEC §7).
- **Checked:**
  - Removed the `xfail` mark. All 6 tests written before the code passed.
  - Added a 7th test that runs the fixture workouts through `HevyClient` and then
    `recent_sessions`.
  - Full suite: 46 passed. `ty check` is clean.
- **Note:** if an exercise appears twice in one workout, each appearance counts as its
  own session. The spec doesn't say what should happen here. **TODO (me):** decide
  whether that's right.
- **Changed / rejected:** **TODO (me)**

### Nov 24: config.py
- **Used for:** implementing `load_config`, plus `hevy-coach.example.toml` and 30 tests.
- **Decisions the AI made, to review** (SPEC §3.1 is updated to match):
  - A key for the other mode in a routine or exercise section is an error.
  - `[defaults]` may hold keys for either mode.
  - When an override switches the mode, it inherits only the shared keys.
  - `mode` may be set in `[defaults]`.
- **AI mistake caught:** the first version failed `ty check`. The settings dict was
  inferred as `dict[str, float | Any]` and passed with `**` into `int` fields. Fixed
  by typing it as `dict[str, Any]`, with a comment explaining that each value was
  already checked by `_check_value`. Found by running `ty check` after the tests
  passed.
- **Checked:** 30 config tests pass, including the example file and 21 error
  messages. Full suite: 76 passed. `ty check` is clean.
- **Changed / rejected:** **TODO (me)**

### Nov 24: rpe.py
- **Used for:** implementing `rpe_percent` from the RTS chart **I supplied** (source:
  LiftVault, cited in `rpe.py` and SPEC §8.2).
- **Rejected:** the AI's from-memory table (see the section at the top).
- **Decisions the AI made, to review:**
  - A half RPE uses the average of the two rows around it, because the chart has only
    whole RPEs.
  - `target_reps` in the config is widened to 1–11 to match the chart.
  - SPEC §3.1 and §8.2 are updated, and the worked example now gives e1RM 384.1 lb.
- **Checked:**
  - 16 rpe tests pass. One checks that every row falls and every column rises, to
    catch typos.
  - The config test for an out-of-range `target_reps` now uses 12.
  - Full suite: 92 passed. `ty check` is clean.
- **Not checked:** the AI did not open the LiftVault page. The values were typed from
  my paste. **TODO (me):** compare them cell by cell, especially 74% at both 4 and 5
  reps @ RPE 7.
- **Changed / rejected:** **TODO (me)**

### Dec 9: bodybuilding.py
- **Used for:** implementing `BodybuildingRule` (SPEC §8.1), with `score` and
  `is_stalled` as public helpers so they can be tested on their own.
- **Decisions the AI made, to review:**
  - A routine set with no weight (bodyweight) → unchanged + warning. This closes the
    SPEC §12 open question for bodybuilding mode; §8.1 is updated.
  - "+1 rep" and "no change" keep the routine's weight exactly, without rounding it.
    **This differs from SPEC §5**, which says every weight a rule produces goes through
    `round_to_plate`. The AI read it as applying only to *computed* weights. The spec
    is not changed. **TODO (me):** decide.
  - Each set keeps its own type (e.g. `failure`).
- **Checked:**
  - 16 tests pass. Full suite: 108 passed. `ty check` is clean, including a check
    that `BodybuildingRule` satisfies `Rule[BodybuildingSettings]`.
  - **Mutation check:** the AI changed `is_stalled` so that N−1 stalls trigger a
    deload, and 3 tests failed. Then it restored the file and confirmed the
    checksum matched.
- **AI slip:** the first mutation script ran in a non-login shell, where `uv` wasn't on
  the PATH, so pytest printed nothing. That looked like "no failures". Caught because
  the expected pytest summary line was missing, and re-run with `bash -l`.
- **Changed / rejected:** **TODO (me)**

### Dec 9: powerlifting.py
- **Used for:** implementing `PowerliftingRule` (SPEC §8.2), with `top_set`,
  `session_e1rm` and `is_dropping` as public helpers.
- **Decisions the AI made, to review:**
  - Two extra "unchanged + warning" cases: a top set with no weight or reps, and a
    routine with no sets. SPEC §8.2 is updated.
  - Back-offs are computed from the *rounded* top weight, which is how the SPEC
    example reads.
- **Checked:**
  - 18 tests pass, with every expected weight worked out by hand in a comment, e.g.
    RPE 7: 315 / 0.80 × 0.82 = 322.9 → 325.
  - Full suite: 126 passed. `ty check` is clean, including the `Rule` protocol check.
  - **Mutation check:** "equal e1RM counts as a drop" failed 2 tests; "skip the deload"
    failed 1. The file was restored and its checksum matched.
- **Changed / rejected:** I chose to do powerlifting before planner/report/cli, which
  the AI had recommended for the demo. **TODO (me):** anything else.

### Dec 9: planner.py, report.py, cli.py
- **Used for:** wiring the whole `hevy-coach plan` command, with golden-file tests.
- **Decisions the AI made, to review** (SPEC §2.3, §8.2 updated):
  - `plan` reads the newest **30 workouts** (`WORKOUTS_TO_FETCH`, three pages).
  - The header's mode comes from the exercises (`powerlifting + bodybuilding` when
    mixed), because `Plan` doesn't store the routine's mode.
  - **Spec conflict found and resolved:** §8.2 put the exercise name in powerlifting
    warnings, and §2.3 also puts it in front of every warning line, so the name would
    have been printed twice. Powerlifting warnings no longer include the name, and
    both sections are updated.
  - The config is loaded and checked *before* the API key, so a config mistake shows
    up even without a key.
  - Equal sets next to each other are grouped in the table, which is how the
    powerlifting top set and back-offs show separately.
- **Checked:**
  - Before writing the golden files, the AI printed the real output for both fixture
    routines and checked each number by hand: Bench no change (10/10/9 < 10), Incline
    → 65 × 8, Lateral warning, Squat 315 / 0.82 = 384.1 → 315 / 285. The golden files
    were then generated with `UPDATE_GOLDEN=1` and found to be identical.
  - 18 new CLI/report/planner tests. Full suite: 144 passed. `ty check` is clean.
  - Ran the installed `hevy-coach` command: no key → exit 2; unknown routine → exit 3;
    one-line errors.
- **Not checked:** a live dry run or a live `--apply` against my account. **TODO (me).**
- **AI slip:** PowerShell 5.1 dropped the inner double quotes in a `wsl bash -lc`
  command, so a check silently stopped half way. Caught because the output stopped
  after `---`. Re-run from a script file.
- **Changed / rejected:** I chose powerlifting before this; no other changes yet.
  **TODO (me)**

### Dec 9: README.md
- **Used for:** the README. It covers what the tool does, requirements, install, API
  key and config setup, an example for each mode with the arithmetic explained, a
  warning to try `--apply` on a copy first, how the rules work, the RPE chart source,
  exit codes, and development commands.
- **Checked:** a script pulled the README's code blocks out and checked them:
  - The TOML example loads through `load_config`, and its Leg Extension override
    really switches to bodybuilding.
  - Both output examples are identical to `tests/golden/push_a.txt` and
    `squat_day.txt`.
  - The relative links resolve.
- **Not checked:**
  - Where Hevy keeps the API key ("Settings → Developer") came from the AI's memory.
  - The `uv pip install git+...` line can't work until the repo is pushed.
  - **TODO (me):** check both.
- **Changed / rejected:** **TODO (me)**

### Dec 10: REPORT.md
- **Used for:** drafting REPORT.md from this log, the SPEC and the project overview.
  It covers what was built, what is left, two design decisions (where kg becomes lb;
  unit vs system tests), the AI log with the RPE table as the main mistake, and who did
  what.
- **Checked:**
  - The report's numbers against the repo: 144 unit tests, 6 system tests, `ty check`
    clean.
  - The relative links resolve.
  - Length: about 1,900 words, which may be a little over "two or three pages".
- **Not done by the AI:** anything only I can confirm is marked **TODO (you)** in the
  report: whether a live `--apply` was tried, the cell-by-cell chart check, and help
  received.
- **Changed / rejected:** **TODO (me)**

### Dec 10: my own hevy-coach.toml
- **Used for:** drafting `hevy-coach.toml` (gitignored) from my recorded routines. It
  covers Push v2, Pull v2 and Legs v2, with all bodybuilding defaults at 8–12. Overrides
  use the rep ranges already set in Hevy (10–15, 12–20). Powerlifting for Squat is
  left commented out, because the heavy set isn't the first working set yet.
- **Checked:**
  - The config loads.
  - Every routine and override title matches the recorded routines exactly.
  - The file is gitignored.
  - An offline dry run of all three routines against my recorded responses (GET only,
    no key) exits 0.
- **Found:** most exercises can't progress on my real data, for three reasons:
  - rep-range routine sets have `reps: null` (see "Places where the AI was wrong");
  - many routines use a different weight on each set (e.g. 70/80/75 lb), and the
    bodybuilding rule plans from the first set only;
  - bodyweight sets are logged as 0 lb, not as "no weight".
- **Changed / rejected:** **TODO (me)**

### Dec 11: fixed-rep routines instead of rep-range support
- **Rejected:** the AI's offer to add Hevy rep-range support to the client and the
  bodybuilding rule. **Chose instead:** new routines with a fixed rep target per set.
- **Used for:** `scripts/make_fixed_rep_routines.py`.
  - It copies routines (e.g. Push v2 → Push v3). A rep range becomes its start
    (8–12 → 8), and a fixed rep number is kept. Everything else is copied, and the
    originals are never touched.
  - It's a dry run unless `--create` is given. `--from-file` runs it fully offline.
- **Also:** `hevy-coach.toml` now points at the v3 names, and the README explains the
  script and recommends straight sets.
- **Checked:**
  - 6 new tests, including that every set of my recorded v2 routines gets a target.
    Full suite: 150 passed. `ty check` is clean, after annotating test dicts as
    `dict[str, Any]`.
  - An offline dry run on my recorded routines: every set gets a target, and the script
    refuses to overwrite an existing routine name (exit 3).
  - An offline `hevy-coach plan` on the converted routines plus my recorded workouts:
    all 9 "no rep target" warnings are gone.
- **Found:** most exercises still plan "no change". From my logged sets, that's
  correct: later sets miss the target (e.g. Lat Pulldown 10/7/6 vs 8), and lighter
  back-off sets (200/190/180 lb) always fail the "weight ≥ routine weight" check.
  Straight sets do progress (Hip Adduction 10/10/10 → 11).
- **Not checked:** the real POST to `/v1/routines` (the body format is unverified,
  like the PUT). **TODO (me):** run with `--create` and check the new routines in the
  app.
- **Changed / rejected:** **TODO (me)**

### Dec 11: bodybuilding judges only the heaviest set
- **Asked for:** progression should compare only the heaviest set.
- **The AI asked me** what should happen to back-off sets. **I chose:** every set moves
  by the same step, so the gaps are kept (200/190/180 → 205/195/185). I turned down
  "only change the top set" and "flatten every set to the top weight" (the old
  behaviour).
- **Changed:**
  - `heaviest()` moved into `progression/base.py`, shared with powerlifting's
    `top_set`.
  - The bodybuilding rule takes `w` and `t` from the routine's heaviest set, and judges
    only the newest session's heaviest set.
  - SPEC §8.1, the README and REPORT are updated.
- **Side effect:** with straight sets, the heaviest set is just the first one. The Push
  A fixture's Bench (10/10/9, target 10) went from "no change" to "+1 rep". Before
  accepting the regenerated golden file, the AI checked it by hand: only the Bench line
  changed. The README example was updated to match.
- **Checked:**
  - 10 new or changed bodybuilding tests: pyramid +1, pyramid top of range keeping the
    gaps, the heaviest set not first, the routine target from its heaviest set, a
    bodyweight back-off. Two deload tests were changed to sessions that really miss
    the target (9/9/9), so they still test stall counting.
  - Full suite: 156 passed. `ty check` is clean.
  - **Mutation check:** "judge the last set" failed 6 tests; "flatten back-offs to the
    top weight" failed 1. The file was restored and its checksum matched.
  - Offline on my v3 routines and recorded workouts, most exercises now progress, and
    spot-checks by hand were correct.
- **Changed / rejected:** see above. **TODO (me):** anything else.

### Dec 11: HTTP 400 on the first real routine write
- **Me:** ran `make_fixed_rep_routines.py --create`, and Hevy answered `HTTP 400:
  Unrecognized key(s) in object: 'title'` (7 times, one per exercise of Push v3).
- **Fix:** a new `EXERCISE_READ_ONLY_KEYS` in `client.py` (`READ_ONLY_KEYS` +
  `title`) is used for exercises in both the PUT body (`--apply`) and the script's
  POST body. The script's summary now takes exercise names from the source routine.
  SPEC §6 and §12 are updated.
- **Checked:**
  - New tests: the PUT and POST bodies have no exercise `title`, and the routine keeps
    its own `title`.
  - Full suite: 159 passed. `ty check` is clean.
  - Offline dry run of the script still prints correctly.
- **Me, after the fix:** re-ran `--create`, and it succeeded: Push v3, Pull v3 and Legs
  v3 now exist in Hevy. So the POST body is confirmed. The PUT body (`--apply`) uses
  the same exercise rule but is still unconfirmed live.

### Dec 11: live `--apply`
- **Me:** ran `hevy-coach plan --routine "Push v3" --apply`. It worked, so the PUT body
  is now confirmed live, alongside the POST.
- **Used for:** updating REPORT.md ("what is left undone" now describes what was found
  and fixed on real data), SPEC §12 (the PUT question is resolved) and the overview.
- **Checked by the AI:** nothing new. This entry records my result.
- **Me, final checks:** `uv run pytest`, `uv run ty check`, and the live system tests
  (`HEVY_COACH_ROUTINE="Push v3" ... uv run pytest -m system`) all passed.

### Dec 11: demo video script
- **Used for:** `resources/DEMO_SCRIPT.md`, a timed script for the ≤6-minute video. It
  covers the program running live (config, dry run, `--apply`, the result in Hevy),
  the tests (unit, ty, system), and three pieces of code with what they do and why:
  `round_to_plate`, the heaviest-set rule, and `EXERCISE_READ_ONLY_KEYS`. It also adds
  a video-link placeholder at the top of REPORT.md.
- **Checked:**
  - The line numbers the script points to, using grep on the current code.
  - The test counts (159 unit, 6 system).
  - The two numbers it quotes: `round(26.5) == 26` in Python, and the AI's RPE table
    gave 365 lb vs the chart's 384 lb.
- **Not checked:** what my live dry run will show on the day. The script says to
  rehearse it and pick the routine with the most progression.
- **Changed / rejected:** **TODO (me)**

<!-- New entries go above this line, newest last. Keep each one short:
### <date>: <task>
- **Used for:** ...
- **Checked:** ... (commands run, lines read, values compared against a source)
- **Changed / rejected:** ...
-->
