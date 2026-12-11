"""PowerliftingRule (SPEC §8.2). Histories are newest first."""

import pytest

from hevy_coach.models import PowerliftingSettings, Prescription, WorkSet
from hevy_coach.progression.base import Rule
from hevy_coach.progression.powerlifting import (
    PowerliftingRule,
    is_dropping,
    session_e1rm,
    top_set,
)
from tests.factories import session, sets, ws

# 3 @ 8 top set, back-offs 3 reps at -10%, deload after 2 drops by 10%
SETTINGS = PowerliftingSettings(target_reps=3, target_rpe=8, backoff_reps=3)
CURRENT = (ws(315, 3, 8), *sets(285, 3, 3, 3))  # routine: 1 top + 3 back-offs
SQUAT = dict(title="Squat (Barbell)", template_id="TPL-SQUAT")

# ty checks that PowerliftingRule really satisfies the Rule protocol.
_rule: Rule[PowerliftingSettings] = PowerliftingRule()


def logged(top_lb: float, reps: int = 3, rpe: float | None = 8) -> tuple[WorkSet, ...]:
    """One logged session: a top set and three back-offs at -10%."""
    return (ws(top_lb, reps, rpe), *sets(top_lb * 0.9, 3, 3, 3))


def plan(*history_newest_first: tuple[WorkSet, ...], current=CURRENT,
         settings: PowerliftingSettings = SETTINGS) -> Prescription:
    n = len(history_newest_first)
    history = [session(n - i, *s, **SQUAT) for i, s in enumerate(history_newest_first)]
    return PowerliftingRule().next(current, history, settings)


def weights(p: Prescription) -> list[float | None]:
    return [s.weight_lb for s in p.sets]


# --- the worked example in SPEC §8.2 ------------------------------------------


def test_spec_example() -> None:
    p = plan(logged(315))  # 315 x 3 @ 8 -> e1RM 384.1
    assert weights(p) == [315, 285, 285, 285]  # back-offs 283.5 -> 285
    assert p.reason == "e1RM 384.1 lb"
    top, *backoffs = p.sets
    assert (top.reps, top.rpe) == (3, 8)
    assert all((s.reps, s.rpe) == (3, None) for s in backoffs)


def test_different_target_uses_the_chart() -> None:
    settings = PowerliftingSettings(target_reps=5, target_rpe=8, backoff_reps=5)
    p = plan(logged(315), settings=settings)  # 384.1 * 0.77 = 295.8 -> 295
    assert weights(p)[0] == 295
    assert [s.reps for s in p.sets] == [5, 5, 5, 5]


def test_easier_session_raises_the_target() -> None:
    p = plan(logged(315, rpe=7))  # 315 / 0.80 = 393.75 -> * 0.82 = 322.9 -> 325
    assert weights(p)[0] == 325


def test_half_rpe() -> None:
    p = plan(logged(315, rpe=8.5))  # 315 / 0.855 = 368.4 -> * 0.82 = 302.1 -> 300
    assert weights(p)[0] == 300


def test_backoff_drop_and_reps_come_from_settings() -> None:
    settings = PowerliftingSettings(
        target_reps=3, target_rpe=8, backoff_reps=5, backoff_drop_pct=20
    )
    p = plan(logged(315), settings=settings)  # 315 * 0.8 = 252 -> 250
    assert weights(p) == [315, 250, 250, 250]
    assert [s.reps for s in p.sets] == [3, 5, 5, 5]


# --- deload ------------------------------------------------------------------


def test_deload_after_exactly_n_drops() -> None:
    p = plan(logged(300), logged(305), logged(315))  # e1RM falls twice
    # 300 / 0.82 * 0.82 * 0.9 = 270; back-offs 243 -> 245
    assert weights(p) == [270, 245, 245, 245]
    assert p.reason == "deload after 2 e1RM drops"


def test_n_minus_one_drops_is_not_a_deload() -> None:
    assert plan(logged(300), logged(315)).reason.startswith("e1RM")


def test_a_rise_in_between_resets_it() -> None:
    assert plan(logged(300), logged(315), logged(305)).reason.startswith("e1RM")


def test_equal_e1rm_is_not_a_drop() -> None:
    assert plan(logged(300), logged(300), logged(315)).reason.startswith("e1RM")


def test_sessions_without_rpe_are_left_out_of_the_series() -> None:
    p = plan(logged(300), logged(310, rpe=None), logged(305), logged(315))
    assert p.reason == "deload after 2 e1RM drops"


def test_is_dropping() -> None:
    assert is_dropping([300, 305, 315], 2)
    assert not is_dropping([300, 305], 2)
    assert not is_dropping([300, 305, 305], 2)


# --- unusable top sets -------------------------------------------------------


def test_no_rpe_on_the_newest_top_set_warns() -> None:
    p = plan(logged(315, rpe=None), logged(305))
    assert p.sets == CURRENT
    assert p.reason == "no change"
    assert p.warning == "top set has no RPE logged"


def test_outside_the_rpe_table_warns() -> None:
    p = plan(logged(225, reps=12))
    assert p.sets == CURRENT
    assert p.warning == "outside RPE table"


def test_no_history_warns() -> None:
    p = PowerliftingRule().next(CURRENT, [], SETTINGS)
    assert p.sets == CURRENT
    assert p.warning == "no sessions found in the last 6 workouts"


def test_top_set_tie_takes_the_earlier_set() -> None:
    s = session(1, ws(315, 3, None), ws(315, 2, 9), **SQUAT)
    top = top_set(s)
    assert top is not None and top.reps == 3
    assert session_e1rm(s) is None  # the earlier set has no RPE


def test_top_set_is_the_heaviest_not_the_first() -> None:
    s = session(1, ws(285, 3), ws(315, 3, 8), **SQUAT)
    assert session_e1rm(s) == pytest.approx(315 / 0.82)


# --- shape of the result -----------------------------------------------------


def test_set_count_and_types_are_kept() -> None:
    current = (ws(315, 3, 8), ws(285, 3), ws(285, 3, type="failure"))
    p = plan(logged(315), current=current)
    assert [s.type for s in p.sets] == ["normal", "normal", "failure"]


def test_top_set_only_routine() -> None:
    p = plan(logged(315), current=(ws(315, 3, 8),))
    assert weights(p) == [315]
