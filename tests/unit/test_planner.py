"""make_plan and apply_plan (SPEC §9)."""

from pytest_httpx import HTTPXMock

from hevy_coach.client import BASE_URL, HevyClient
from hevy_coach.config import load_config
from hevy_coach.models import ExercisePlan, Plan, Prescription, Routine, RoutineExercise
from hevy_coach.planner import apply_plan, make_plan
from tests.conftest import load_api_fixture
from tests.factories import sets, warmup, ws
from tests.unit.test_config import EXAMPLE


def fixture_plan(httpx_mock: HTTPXMock, routine_title: str) -> Plan:
    """Plan a fixture routine with the example config, through the real client."""
    httpx_mock.add_response(
        url=f"{BASE_URL}/v1/routines?page=1&pageSize=10",
        json=load_api_fixture("routines_page1"),
    )
    for page in (1, 2):
        httpx_mock.add_response(
            url=f"{BASE_URL}/v1/workouts?page={page}&pageSize=10",
            json=load_api_fixture(f"workouts_page{page}"),
        )
    client = HevyClient("test-key")
    routine = next(r for r in client.get_routines() if r.title == routine_title)
    config = load_config(EXAMPLE).routines[routine_title]
    return make_plan(routine, client.get_workouts(limit=30), config)


def test_push_a(httpx_mock: HTTPXMock) -> None:
    plan = fixture_plan(httpx_mock, "Push A")
    bench, incline, lateral = plan.exercises

    # last 10/10/9: the heaviest set (the first 185) reached the target of 10
    assert [s.reps for s in bench.after.sets] == [11, 11, 11]
    assert bench.after.reason == "+1 rep"
    assert {s.weight_lb for s in incline.after.sets} == {65.0}  # 12/12/12 at 60
    assert incline.after.reason == "top of range"
    assert lateral.after.warning is not None  # no history in the fixtures
    assert all(ep.mode == "bodybuilding" for ep in plan.exercises)


def test_before_is_working_sets_only(httpx_mock: HTTPXMock) -> None:
    bench = fixture_plan(httpx_mock, "Push A").exercises[0]
    assert [s.weight_lb for s in bench.before] == [185.0, 185.0, 185.0]  # no 135 warm-up


def test_squat_day_uses_powerlifting(httpx_mock: HTTPXMock) -> None:
    squat = fixture_plan(httpx_mock, "Squat Day").exercises[0]
    assert squat.mode == "powerlifting"
    assert [s.weight_lb for s in squat.after.sets] == [315.0, 285.0, 285.0, 285.0]
    assert squat.after.reason == "e1RM 384.1 lb"


def test_apply_plan_keeps_warmups_and_raw(httpx_mock: HTTPXMock) -> None:
    plan = fixture_plan(httpx_mock, "Squat Day")
    new = apply_plan(plan)
    squat = new.exercises[0]
    assert [s.type for s in squat.sets[:2]] == ["warmup", "warmup"]
    assert [s.weight_lb for s in squat.sets[:2]] == [135.0, 225.0]
    assert squat.raw is plan.routine.exercises[0].raw
    assert new.raw is plan.routine.raw


def test_apply_plan_puts_sets_back_in_position() -> None:
    # warm-ups in between working sets stay exactly where they were
    ex = RoutineExercise(
        "Bench", "TPL-BENCH", (warmup(95, 10), ws(185, 10), warmup(135, 5), ws(185, 10)), {}
    )
    routine = Routine("r1", "Push", (ex,), {})
    after = Prescription(sets(190, 8, 8), "top of range")
    plan = Plan(routine, (ExercisePlan("Bench", "bodybuilding", sets(185, 10, 10), after),))
    new_sets = apply_plan(plan).exercises[0].sets
    assert [(s.type, s.weight_lb) for s in new_sets] == [
        ("warmup", 95), ("normal", 190), ("warmup", 135), ("normal", 190)
    ]
