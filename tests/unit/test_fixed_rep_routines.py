"""scripts/make_fixed_rep_routines.py: the conversion from rep ranges to fixed reps."""

import copy
import importlib.util
import json
from pathlib import Path
from typing import Any

REPO = Path(__file__).parents[2]
_spec = importlib.util.spec_from_file_location(
    "make_fixed_rep_routines", REPO / "scripts" / "make_fixed_rep_routines.py"
)
assert _spec is not None and _spec.loader is not None
script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(script)

RANGE_SET: dict[str, Any] = {
    "index": 0, "type": "normal", "weight_kg": 90.7186, "reps": None,
    "distance_meters": None, "duration_seconds": None, "custom_metric": None,
    "rep_range": {"start": 8, "end": 12},
}
ROUTINE: dict[str, Any] = {
    "id": "id-5", "title": "Pull v2", "folder_id": None,
    "created_at": "2026-09-30T03:51:13Z", "updated_at": "2026-11-20T03:13:01Z",
    "exercises": [
        {
            "index": 0, "title": "Lat Pulldown (Cable)", "notes": None,
            "exercise_template_id": "6A6C31A5", "superset_id": None, "rest_seconds": 150,
            "sets": [
                {**RANGE_SET, "index": 0, "type": "warmup", "weight_kg": 40.8, "reps": 10,
                 "rep_range": None},
                {**RANGE_SET, "index": 1},
                {**RANGE_SET, "index": 2, "rep_range": {"start": 9, "end": None}},
                {**RANGE_SET, "index": 3, "reps": 12, "rep_range": None},
            ],
        }
    ],
}


def converted() -> dict:
    return script.to_fixed_rep_routine(ROUTINE, "Pull v3")["routine"]


def test_rep_range_becomes_its_start() -> None:
    sets = converted()["exercises"][0]["sets"]
    assert [s["reps"] for s in sets] == [10, 8, 9, 12]
    assert all("rep_range" not in s for s in sets)


def test_everything_else_is_copied() -> None:
    body = converted()
    ex = body["exercises"][0]
    assert body["title"] == "Pull v3"
    assert body["folder_id"] is None
    assert ex["rest_seconds"] == 150
    assert ex["exercise_template_id"] == "6A6C31A5"
    assert [s["type"] for s in ex["sets"]] == ["warmup", "normal", "normal", "normal"]
    assert [s["weight_kg"] for s in ex["sets"]] == [40.8, 90.7186, 90.7186, 90.7186]


def test_server_owned_keys_are_dropped() -> None:
    body = converted()
    assert not {"id", "created_at", "updated_at"} & body.keys()
    assert "index" not in body["exercises"][0]
    assert all("index" not in s for s in body["exercises"][0]["sets"])


def test_exercises_have_no_title() -> None:
    # Hevy rejects it: "Unrecognized key(s) in object: 'title'" (HTTP 400)
    assert all("title" not in ex for ex in converted()["exercises"])


def test_summary_names_exercises_from_the_source() -> None:
    body = script.to_fixed_rep_routine(ROUTINE, "Pull v3")
    assert script.describe(ROUTINE, body) == ["  Lat Pulldown (Cable): 8 @ 200 lb, 9 @ 200 lb, 12 @ 200 lb"]


def test_the_original_routine_is_not_changed() -> None:
    before = copy.deepcopy(ROUTINE)
    converted()
    assert ROUTINE == before


def test_no_target_at_all_stays_none_and_is_reported() -> None:
    routine = copy.deepcopy(ROUTINE)
    routine["exercises"][0]["sets"] = [{**RANGE_SET, "rep_range": None}]
    body = script.to_fixed_rep_routine(routine, "X")
    assert body["routine"]["exercises"][0]["sets"][0]["reps"] is None
    assert "no rep target" in script.describe(routine, body)[0]


def test_my_recorded_v2_routines_all_get_targets() -> None:
    recorded = REPO / "tests" / "fixtures" / "api" / "recorded" / "routines_page1.json"
    routines = {r["title"]: r for r in json.loads(recorded.read_text())["routines"]}
    for name in ("Push v2", "Pull v2", "Legs v2"):
        body = script.to_fixed_rep_routine(routines[name], name.replace("v2", "v3"))
        for ex in body["routine"]["exercises"]:
            for s in ex["sets"]:
                assert s["reps"] is not None, (name, ex["title"])
                assert "rep_range" not in s
