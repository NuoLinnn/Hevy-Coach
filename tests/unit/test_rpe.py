"""rpe_percent and e1rm (SPEC §8.2), against the RTS chart in rpe.py."""

import pytest

from hevy_coach.progression.rpe import RPE_TABLE, e1rm, rpe_percent


@pytest.mark.parametrize(
    ("reps", "rpe", "expected"),
    [
        (1, 10, 1.00),
        (3, 8, 0.82),
        (5, 8, 0.77),
        (4, 7, 0.74),  # the chart has 74% for both 4 and 5 reps @ 7
        (5, 7, 0.74),
        (11, 7, 0.58),
        (11, 10, 0.64),
        (2, 9, 0.91),
    ],
)
def test_chart_values(reps: int, rpe: float, expected: float) -> None:
    assert rpe_percent(reps, rpe) == pytest.approx(expected)


def test_half_rpe_is_the_average_of_the_rows_around_it() -> None:
    assert rpe_percent(3, 8.5) == pytest.approx((0.82 + 0.89) / 2)
    assert rpe_percent(1, 9.5) == pytest.approx((0.95 + 1.00) / 2)


def test_chart_is_consistent() -> None:
    # Catches typos: more reps never needs a higher %, a higher RPE always does.
    for row in RPE_TABLE.values():
        assert len(row) == 11
        assert list(row) == sorted(row, reverse=True)
    for reps in range(11):
        column = [RPE_TABLE[rpe][reps] for rpe in (7, 8, 9, 10)]
        assert column == sorted(column) and len(set(column)) == 4


@pytest.mark.parametrize(
    ("reps", "rpe"), [(0, 8), (12, 8), (3, 6.5), (3, 10.5), (3, 8.25)]
)
def test_outside_the_table_raises(reps: int, rpe: float) -> None:
    with pytest.raises(ValueError):
        rpe_percent(reps, rpe)


def test_e1rm() -> None:
    assert e1rm(315, 3, 8) == pytest.approx(315 / 0.82)  # ≈ 384.1 lb
    assert e1rm(405, 1, 10) == pytest.approx(405)
