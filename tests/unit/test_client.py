"""HevyClient against mocked HTTP (SPEC §6). No request reaches api.hevyapp.com."""

import dataclasses
import json
import time

import httpx
import pytest
from pytest_httpx import HTTPXMock

from hevy_coach.client import BASE_URL, HevyAPIError, HevyClient
from hevy_coach.models import WorkSet
from tests.conftest import load_api_fixture

ROUTINES_URL = f"{BASE_URL}/v1/routines?page=1&pageSize=10"
WORKOUTS_P1 = f"{BASE_URL}/v1/workouts?page=1&pageSize=10"
WORKOUTS_P2 = f"{BASE_URL}/v1/workouts?page=2&pageSize=10"


def test_sends_api_key_header(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(url=ROUTINES_URL, json=load_api_fixture("routines_page1"))
    HevyClient("test-key").get_routines()
    request = httpx_mock.get_request()
    assert request is not None
    assert request.headers["api-key"] == "test-key"


def test_get_routines_converts_kg_to_lb(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(url=ROUTINES_URL, json=load_api_fixture("routines_page1"))
    routines = HevyClient("test-key").get_routines()

    assert [r.title for r in routines] == ["Push A", "Squat Day"]
    bench = routines[0].exercises[0]
    assert bench.exercise_template_id == "TPL-BENCH"
    assert bench.sets[0] == WorkSet("warmup", 135.0, 10)
    assert [s.weight_lb for s in bench.sets[1:]] == [185.0, 185.0, 185.0]
    assert bench.raw["rest_seconds"] == 180


def test_get_workouts_reads_every_page(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(url=WORKOUTS_P1, json=load_api_fixture("workouts_page1"))
    httpx_mock.add_response(url=WORKOUTS_P2, json=load_api_fixture("workouts_page2"))
    workouts = HevyClient("test-key").get_workouts(limit=10)

    assert [w.id for w in workouts] == [
        "workout-4",
        "workout-3",
        "workout-2",
        "workout-1",
    ]
    assert len(httpx_mock.get_requests()) == 2


def test_get_workouts_stops_at_limit(httpx_mock: HTTPXMock) -> None:
    # Only page 1 is registered: asking for page 2 would fail the test.
    httpx_mock.add_response(url=WORKOUTS_P1, json=load_api_fixture("workouts_page1"))
    workouts = HevyClient("test-key").get_workouts(limit=2)
    assert [w.id for w in workouts] == ["workout-4", "workout-3"]


def test_rpe_is_read(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(url=WORKOUTS_P1, json=load_api_fixture("workouts_page1"))
    squat_day = HevyClient("test-key").get_workouts(limit=3)[1]
    top, *backoffs = [s for s in squat_day.sessions[0].sets if s.is_working]
    assert (top.weight_lb, top.reps, top.rpe) == (315.0, 3, 8.0)
    assert all(s.rpe is None for s in backoffs)


@pytest.mark.parametrize("status", [401, 403])
def test_auth_error_names_the_key(httpx_mock: HTTPXMock, status: int) -> None:
    httpx_mock.add_response(url=ROUTINES_URL, status_code=status)
    with pytest.raises(HevyAPIError, match="HEVY_API_KEY"):
        HevyClient("bad-key").get_routines()


def test_429_is_retried_once(
    httpx_mock: HTTPXMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The client must call time.sleep (not `from time import sleep`) for this patch.
    sleeps: list[float] = []
    monkeypatch.setattr(time, "sleep", sleeps.append)
    httpx_mock.add_response(url=ROUTINES_URL, status_code=429)
    httpx_mock.add_response(url=ROUTINES_URL, json=load_api_fixture("routines_page1"))

    assert len(HevyClient("test-key").get_routines()) == 2
    assert sleeps == [2]


def test_429_twice_gives_up(
    httpx_mock: HTTPXMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(time, "sleep", lambda _: None)
    httpx_mock.add_response(url=ROUTINES_URL, status_code=429)
    httpx_mock.add_response(url=ROUTINES_URL, status_code=429)
    with pytest.raises(HevyAPIError, match="rate limited"):
        HevyClient("test-key").get_routines()


def test_missing_field_is_unexpected_response(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(url=ROUTINES_URL, json={"page": 1})
    with pytest.raises(HevyAPIError, match="unexpected response"):
        HevyClient("test-key").get_routines()


def test_put_routine_keeps_raw_fields_and_sends_kg(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(url=ROUTINES_URL, json=load_api_fixture("routines_page1"))
    httpx_mock.add_response(
        method="PUT", url=f"{BASE_URL}/v1/routines/routine-push-a", json={}
    )
    client = HevyClient("test-key")
    push_a = client.get_routines()[0]

    bench = push_a.exercises[0]
    heavier = (bench.sets[0],) + tuple(
        dataclasses.replace(s, weight_lb=190.0) for s in bench.sets[1:]
    )
    new_bench = dataclasses.replace(bench, sets=heavier)
    client.put_routine(
        dataclasses.replace(push_a, exercises=(new_bench, *push_a.exercises[1:]))
    )

    put = httpx_mock.get_requests(method="PUT")[0]
    body = json.loads(put.content)["routine"]
    sent_bench = body["exercises"][0]
    assert body["title"] == "Push A"
    assert sent_bench["rest_seconds"] == 180
    assert sent_bench["sets"][0]["weight_kg"] == 61.2349  # unchanged set: sent as-is
    assert [s["weight_kg"] for s in sent_bench["sets"][1:]] == pytest.approx(
        [86.1826] * 3, abs=1e-3
    )


def put_body_after_no_changes(httpx_mock: HTTPXMock) -> dict:
    httpx_mock.add_response(url=ROUTINES_URL, json=load_api_fixture("routines_page1"))
    httpx_mock.add_response(
        method="PUT", url=f"{BASE_URL}/v1/routines/routine-push-a", json={}
    )
    client = HevyClient("test-key")
    client.put_routine(client.get_routines()[0])
    return json.loads(httpx_mock.get_requests(method="PUT")[0].content)["routine"]


def test_put_unchanged_routine_sends_hevy_values_back(httpx_mock: HTTPXMock) -> None:
    body = put_body_after_no_changes(httpx_mock)
    original = load_api_fixture("routines_page1")["routines"][0]
    for sent, orig in zip(body["exercises"], original["exercises"], strict=True):
        assert sent["sets"] == [
            {k: v for k, v in s.items() if k != "index"} for s in orig["sets"]
        ]


def test_put_drops_read_only_keys(httpx_mock: HTTPXMock) -> None:
    body = put_body_after_no_changes(httpx_mock)
    assert not {"id", "created_at", "updated_at"} & body.keys()
    assert "index" not in body["exercises"][0]
    assert "index" not in body["exercises"][0]["sets"][0]


def test_put_exercises_have_no_title(httpx_mock: HTTPXMock) -> None:
    # Hevy rejects it: "Unrecognized key(s) in object: 'title'" (HTTP 400)
    body = put_body_after_no_changes(httpx_mock)
    assert body["title"] == "Push A"  # the routine keeps its title
    for ex in body["exercises"]:
        assert "title" not in ex
        assert ex["exercise_template_id"].startswith("TPL-")


def test_timeout_is_an_api_error(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_exception(httpx.ReadTimeout("slow"), url=ROUTINES_URL)
    with pytest.raises(HevyAPIError, match="timed out"):
        HevyClient("test-key").get_routines()


def test_server_error_names_the_status(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(url=ROUTINES_URL, status_code=500)
    with pytest.raises(HevyAPIError, match="500"):
        HevyClient("test-key").get_routines()


def test_unknown_set_type_is_unexpected_response(httpx_mock: HTTPXMock) -> None:
    body = load_api_fixture("routines_page1")
    body["routines"][0]["exercises"][0]["sets"][0]["type"] = "superset"
    httpx_mock.add_response(url=ROUTINES_URL, json=body)
    with pytest.raises(HevyAPIError, match="unknown set type"):
        HevyClient("test-key").get_routines()
