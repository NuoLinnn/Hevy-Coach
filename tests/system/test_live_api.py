"""Does the real API still look like the fixtures the unit tests are built on?

Each test checks that every key the synthetic fixtures use also appears in the live
response. If Hevy renames a field, these tests fail even though the unit tests pass.
GET only: nothing here writes to the account.
"""

import os
from datetime import datetime
from typing import Any

import httpx
import pytest

from hevy_coach.cli import main
from hevy_coach.client import BASE_URL
from tests.conftest import load_api_fixture

pytestmark = pytest.mark.system


def missing_keys(fixture: dict[str, Any], live: dict[str, Any]) -> set[str]:
    return set(fixture) - set(live)


def check_shape(fixture_body: dict[str, Any], live_body: dict[str, Any], items: str) -> None:
    assert not missing_keys(fixture_body, live_body), "top level"
    if not live_body[items]:
        pytest.skip(f"the account has no {items}")
    f_item, l_item = fixture_body[items][0], live_body[items][0]
    assert not missing_keys(f_item, l_item), items
    f_ex, l_ex = f_item["exercises"][0], l_item["exercises"][0]
    assert not missing_keys(f_ex, l_ex), "exercise"
    assert not missing_keys(f_ex["sets"][0], l_ex["sets"][0]), "set"


def get_page(live: httpx.Client, path: str, page: int) -> dict[str, Any]:
    response = live.get(path, params={"page": page, "pageSize": 10})
    assert response.status_code == 200, response.text
    return response.json()


def test_routines_match_fixture_shape(live: httpx.Client) -> None:
    body = get_page(live, "/v1/routines", 1)
    check_shape(load_api_fixture("routines_page1"), body, "routines")


def test_workouts_match_fixture_shape(live: httpx.Client) -> None:
    body = get_page(live, "/v1/workouts", 1)
    check_shape(load_api_fixture("workouts_page1"), body, "workouts")


def test_workouts_are_newest_first(live: httpx.Client) -> None:
    workouts = get_page(live, "/v1/workouts", 1)["workouts"]
    times = [datetime.fromisoformat(w["start_time"]) for w in workouts]
    assert times == sorted(times, reverse=True)


def test_workout_pages_do_not_overlap(live: httpx.Client) -> None:
    first = get_page(live, "/v1/workouts", 1)
    if first["page_count"] < 2:
        pytest.skip("only one page of workouts")
    second = get_page(live, "/v1/workouts", 2)
    ids_1 = {w["id"] for w in first["workouts"]}
    ids_2 = {w["id"] for w in second["workouts"]}
    assert ids_1.isdisjoint(ids_2)


def test_bad_key_is_rejected(api_key: str) -> None:
    # api_key is requested only so this is skipped when no key is set.
    response = httpx.get(
        f"{BASE_URL}/v1/routines",
        params={"page": 1, "pageSize": 1},
        headers={"api-key": "not-a-real-key"},
        timeout=15.0,
    )
    assert response.status_code in (401, 403)


def test_cli_dry_run_on_my_account(
    api_key: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """`hevy-coach plan` without --apply against my real account. Never --apply here.

    Needs HEVY_COACH_ROUTINE (a routine title) and HEVY_COACH_CONFIG (my config file).
    """
    routine = os.environ.get("HEVY_COACH_ROUTINE")
    config = os.environ.get("HEVY_COACH_CONFIG")
    if not routine or not config:
        pytest.skip("set HEVY_COACH_ROUTINE and HEVY_COACH_CONFIG to run")
    code = main(["plan", "--routine", routine, "--config", config])
    out, err = capsys.readouterr()
    assert code == 0, err
    assert out.splitlines()[0].endswith("DRY RUN: nothing sent")
