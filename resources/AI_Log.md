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

<!-- New entries go above this line, newest last. Keep each one short:
### <date>: <task>
- **Used for:** ...
- **Checked:** ... (commands run, lines read, values compared against a source)
- **Changed / rejected:** ...
-->
