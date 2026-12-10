# Test fixtures

## `api/`: fake Hevy API responses (used by the unit tests)

**These are synthetic.** I wrote them by hand in the shape SPEC §6 expects. That shape
has **not yet been checked** against the real API. Once `scripts/record_fixtures.py`
has been run, compare the files in `api/recorded/` with these and fix any field names
that differ, here and in SPEC §6.

Every `weight_kg` value is a whole number of pounds converted to kg, so the tests can
check exact lb values:

| lb | kg | | lb | kg |
|---|---|---|---|---|
| 20 | 9.0718 | | 225 | 102.0582 |
| 60 | 27.2155 | | 275 | 124.7381 |
| 135 | 61.2349 | | 285 | 129.2737 |
| 185 | 83.9146 | | 305 | 138.3459 |
| | | | 315 | 142.8815 |

What the data covers:

- `routines_page1.json`: two routines. In **Push A** (bodybuilding), Bench has a
  warm-up set, and Lateral Raise has **no history**, which gives the "no sessions"
  warning. **Squat Day** (powerlifting) has 2 warm-ups, a 315 lb top set and 3 × 285
  back-offs.
- `workouts_page1.json` (page 1 of 2, newest first):
  - Nov 21 Push A: Bench 185 × 10/10/9, Incline 60 × 12/12/12
  - Nov 19 Squat Day: top set 315 × 3 @ RPE 8
  - Nov 17 Push A: Bench 185 × 10/9/9, Incline 60 × 12/11/10
- `workouts_page2.json` (page 2 of 2): Nov 14 Squat Day, top set 305 × 3 @ RPE 8

## `api/recorded/`: real responses from my account (not committed yet)

Written by `scripts/record_fixtures.py`. Ids are replaced and notes are removed before
saving.

## Rule-test histories

Short histories for the progression rules (plateaus, e1RM drops, missing RPE) are
built in Python with `tests/factories.py` rather than JSON, so each test shows its own
data next to its assertions.
