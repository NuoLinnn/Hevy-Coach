"""report.py formatting (SPEC §2.3). The full table is checked by the golden files."""

from hevy_coach.models import ExercisePlan, Plan, Prescription, Routine
from hevy_coach.report import format_sets, format_weight, render
from tests.factories import sets, ws


def test_format_weight() -> None:
    assert format_weight(185.0) == "185 lb"
    assert format_weight(22.5) == "22.5 lb"
    assert format_weight(None) == "bodyweight"


def test_format_sets_groups_runs() -> None:
    assert format_sets(sets(185, 10, 10, 10)) == "3 × 10 @ 185 lb"
    assert format_sets((ws(315, 3, 8), *sets(285, 3, 3))) == "1 × 3 @ 315 lb, 2 × 3 @ 285 lb"
    assert format_sets(sets(185, 10, 9, 9)) == "1 × 10 @ 185 lb, 2 × 9 @ 185 lb"
    assert format_sets(()) == "-"


def plan_of(*eps: ExercisePlan) -> Plan:
    return Plan(Routine("r1", "Mixed", (), {}), eps)


def test_mixed_modes_in_header_and_applied() -> None:
    bb = ExercisePlan("Leg Curl", "bodybuilding", sets(100, 10), Prescription(sets(100, 11), "+1 rep"))
    pl = ExercisePlan("Squat", "powerlifting", sets(315, 3), Prescription(sets(315, 3), "e1RM 384.1 lb"))
    first = render(plan_of(pl, bb, pl), applied=True).splitlines()[0]
    assert first.startswith("Routine: Mixed (powerlifting + bodybuilding)")
    assert first.endswith("APPLIED")


def test_no_warnings_means_no_blank_line() -> None:
    ep = ExercisePlan("Curl", "bodybuilding", sets(40, 10), Prescription(sets(40, 11), "+1 rep"))
    out = render(plan_of(ep), applied=False)
    assert "warning" not in out and "\n\n" not in out
