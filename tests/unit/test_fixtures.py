"""Checks on the synthetic API fixtures themselves, so later tests can trust them."""

from collections.abc import Iterator
from datetime import datetime
from typing import Any

import pytest

from hevy_coach.units import kg_to_lb
from tests.conftest import load_api_fixture

FILES = ["routines_page1", "workouts_page1", "workouts_page2"]


def all_sets(body: dict[str, Any]) -> Iterator[dict[str, Any]]:
    for item in body.get("routines", []) + body.get("workouts", []):
        for exercise in item["exercises"]:
            yield from exercise["sets"]


@pytest.mark.parametrize("name", FILES)
def test_every_weight_is_a_whole_5_lb(name: str) -> None:
    for s in all_sets(load_api_fixture(name)):
        lb = kg_to_lb(s["weight_kg"])
        assert lb % 5 == 0, (name, s)


def test_workout_pages_are_newest_first() -> None:
    workouts = (
        load_api_fixture("workouts_page1")["workouts"]
        + load_api_fixture("workouts_page2")["workouts"]
    )
    times = [datetime.fromisoformat(w["start_time"]) for w in workouts]
    assert times == sorted(times, reverse=True)


def test_page_counts_agree() -> None:
    p1 = load_api_fixture("workouts_page1")
    p2 = load_api_fixture("workouts_page2")
    assert (p1["page"], p2["page"]) == (1, 2)
    assert p1["page_count"] == p2["page_count"] == 2
