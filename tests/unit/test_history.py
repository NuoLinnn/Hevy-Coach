"""recent_sessions (SPEC §7)."""

from pytest_httpx import HTTPXMock

from hevy_coach.client import BASE_URL, HevyClient
from hevy_coach.history import recent_sessions
from tests.conftest import load_api_fixture
from tests.factories import session, sets, warmup, workout

SQUAT = dict(title="Squat (Barbell)", template_id="TPL-SQUAT")


def test_newest_first_across_workouts() -> None:
    workouts = [
        workout(1, session(1, *sets(185, 10, 9, 9)), title="Push A"),
        workout(5, session(5, *sets(185, 10, 10, 9)), title="Upper (travel)"),
        workout(3, session(3, *sets(185, 10, 10, 10)), title="Push A"),
    ]
    found = recent_sessions(workouts, "TPL-BENCH", lookback=6)
    assert [s.start_time.day for s in found] == [6, 4, 2]  # START is Nov 1


def test_matches_on_template_id_not_title() -> None:
    renamed = session(2, *sets(185, 10), title="Bench (renamed)")
    other = session(2, *sets(315, 3), **SQUAT)
    found = recent_sessions([workout(2, renamed, other)], "TPL-BENCH", lookback=6)
    assert found == [renamed]


def test_warmups_are_removed() -> None:
    s = session(1, warmup(135, 10), *sets(185, 10, 10))
    [found] = recent_sessions([workout(1, s)], "TPL-BENCH", lookback=6)
    assert [x.weight_lb for x in found.sets] == [185, 185]
    assert all(x.is_working for x in found.sets)


def test_session_with_only_warmups_is_skipped() -> None:
    only_warmup = session(2, warmup(135, 10))
    real = session(1, *sets(185, 10))
    found = recent_sessions(
        [workout(2, only_warmup), workout(1, real)], "TPL-BENCH", lookback=6
    )
    assert found == [real]


def test_lookback_is_respected() -> None:
    workouts = [workout(d, session(d, *sets(185, 10))) for d in range(10)]
    found = recent_sessions(workouts, "TPL-BENCH", lookback=3)
    assert [s.start_time.day for s in found] == [10, 9, 8]


def test_on_fixture_workouts_from_the_client(httpx_mock: HTTPXMock) -> None:
    for page in (1, 2):
        httpx_mock.add_response(
            url=f"{BASE_URL}/v1/workouts?page={page}&pageSize=10",
            json=load_api_fixture(f"workouts_page{page}"),
        )
    workouts = HevyClient("test-key").get_workouts(limit=10)

    squat = recent_sessions(workouts, "TPL-SQUAT", lookback=6)
    assert [s.start_time.day for s in squat] == [19, 14]
    assert [s.sets[0].weight_lb for s in squat] == [315.0, 305.0]  # warm-ups gone

    bench = recent_sessions(workouts, "TPL-BENCH", lookback=6)
    assert [[x.reps for x in s.sets] for s in bench] == [[10, 10, 9], [10, 9, 9]]

    assert recent_sessions(workouts, "TPL-LATERAL", lookback=6) == []


def test_no_match_is_empty() -> None:
    assert recent_sessions([workout(1, session(1, *sets(315, 3), **SQUAT))],
                           "TPL-BENCH", lookback=6) == []
