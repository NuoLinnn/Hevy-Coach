"""BodybuildingRule (SPEC §8.1). Histories are newest first."""

from hevy_coach.models import BodybuildingSettings, Prescription, WorkSet
from hevy_coach.progression.base import Rule
from hevy_coach.progression.bodybuilding import BodybuildingRule, is_stalled, score
from tests.factories import session, sets, ws

SETTINGS = BodybuildingSettings(rep_min=8, rep_max=12)  # +5 lb, 3 stalls, -10%
CURRENT = sets(185, 10, 10, 10)  # routine: 3 x 10 @ 185

# ty checks that BodybuildingRule really satisfies the Rule protocol.
_rule: Rule[BodybuildingSettings] = BodybuildingRule()


def plan(*history_newest_first: tuple[WorkSet, ...], current=CURRENT,
         settings: BodybuildingSettings = SETTINGS) -> Prescription:
    n = len(history_newest_first)
    history = [session(n - i, *s) for i, s in enumerate(history_newest_first)]
    return BodybuildingRule().next(current, history, settings)


def shape(p: Prescription) -> tuple[float | None, list[int | None]]:
    """(weight, reps per set), for straight sets: checks every set has one weight."""
    weights = {s.weight_lb for s in p.sets}
    assert len(weights) == 1, p.sets
    return weights.pop(), [s.reps for s in p.sets]


# --- the four outcomes, in order ---------------------------------------------


def test_top_of_range_adds_weight_and_resets_reps() -> None:
    p = plan(sets(185, 12, 12, 12))
    assert shape(p) == (190, [8, 8, 8])
    assert p.reason == "top of range"


def test_only_the_heaviest_set_needs_the_top_of_range() -> None:
    # equal weights: the heaviest set is the first one; later sets don't matter
    p = plan(sets(185, 12, 11, 9))
    assert shape(p) == (190, [8, 8, 8])
    assert p.reason == "top of range"


def test_heaviest_set_at_target_is_plus_one_rep() -> None:
    p = plan(sets(185, 10, 8, 7))  # target 10: the heaviest (first) set hit it
    assert shape(p) == (185, [11, 11, 11])
    assert p.reason == "+1 rep"


def test_plus_one_rep_is_per_set_and_stops_at_rep_max() -> None:
    current = (ws(185, 11), ws(185, 9), ws(185, 12))
    p = plan(sets(185, 11, 8, 8), current=current)
    assert [s.reps for s in p.sets] == [12, 10, 12]


def test_missed_target_is_no_change() -> None:
    p = plan(sets(185, 9, 9, 8))  # heaviest set 9 < target 10
    assert p.sets == CURRENT
    assert (p.reason, p.warning) == ("no change", None)


# --- back-off sets (lighter than the top set) --------------------------------

PYRAMID = (ws(200, 8), ws(190, 8), ws(180, 8))  # routine: 8 @ 200 / 190 / 180


def test_lighter_back_off_sets_are_ignored_for_the_decision() -> None:
    p = plan((ws(200, 10), ws(190, 7), ws(180, 6)), current=PYRAMID)
    assert p.reason == "+1 rep"  # 10 >= 8 on the 200 lb set
    assert [(s.weight_lb, s.reps) for s in p.sets] == [(200, 9), (190, 9), (180, 9)]


def test_top_of_range_shifts_every_set_and_keeps_the_gaps() -> None:
    p = plan((ws(200, 12), ws(190, 7), ws(180, 6)), current=PYRAMID)
    assert p.reason == "top of range"
    assert [(s.weight_lb, s.reps) for s in p.sets] == [(205, 8), (195, 8), (185, 8)]


def test_heaviest_set_need_not_be_first() -> None:
    # logged a lighter set first, then the heavy one
    p = plan((ws(180, 12), ws(200, 9)), current=(ws(180, 8), ws(200, 8)))
    assert p.reason == "+1 rep"  # judged on 200 x 9, not 180 x 12
    assert [s.reps for s in p.sets] == [9, 9]


def test_routine_target_comes_from_its_heaviest_set() -> None:
    # the routine's heaviest set is 200 x 10, so the target is 10 reps at 200 lb
    current = (ws(180, 12), ws(200, 10))
    assert plan((ws(180, 12), ws(200, 9)), current=current).reason == "no change"
    assert plan((ws(180, 12), ws(200, 10)), current=current).reason == "+1 rep"


def test_bodyweight_back_off_set_keeps_no_weight() -> None:
    current = (ws(185, 10), ws(None, 10))
    p = plan((ws(185, 12), ws(None, 12)), current=current)
    assert [(s.weight_lb, s.reps) for s in p.sets] == [(190, 8), (None, 8)]


def test_lighter_weight_than_the_routine_does_not_progress() -> None:
    p = plan(sets(175, 12, 12, 12))
    assert p.reason == "no change"


def test_heavier_weight_than_the_routine_still_counts() -> None:
    assert plan(sets(190, 12, 12, 12)).reason == "top of range"


# --- deload ------------------------------------------------------------------

STALL = sets(185, 9, 9, 9)  # score (185, 27); heaviest set 9 < target 10


def test_deload_after_exactly_n_stalls() -> None:
    p = plan(STALL, STALL, STALL, STALL)  # 3 comparisons, all stalls
    assert shape(p) == (165, [8, 8, 8])  # 185 * 0.9 = 166.5 -> 165
    assert p.reason == "deload after 3 stalls"


def test_n_minus_one_stalls_is_not_a_deload() -> None:
    assert plan(STALL, STALL, STALL).reason == "no change"


def test_one_gain_resets_the_count() -> None:
    gain = sets(185, 10, 10, 9)  # (185, 29)
    worse = sets(185, 9, 9, 8)  # (185, 26)
    # newest first: stall, stall, gain over `worse`
    assert plan(STALL, STALL, gain, worse).reason == "no change"


def test_deload_beats_top_of_range() -> None:
    top = sets(185, 12, 12, 12)
    assert plan(top, top, top, top).reason == "deload after 3 stalls"


def test_deload_rounds_to_the_plate_increment() -> None:
    settings = BodybuildingSettings(rep_min=8, rep_max=12, plate_increment_lb=2.5)
    p = plan(STALL, STALL, STALL, STALL, settings=settings)
    assert shape(p)[0] == 167.5  # 166.5 -> 167.5


# --- score and stall ---------------------------------------------------------


def test_score_counts_reps_at_the_top_weight_only() -> None:
    s = session(1, ws(185, 10), ws(185, 8), ws(165, 12))
    assert score(s) == (185, 18)


def test_heavier_weight_beats_more_reps() -> None:
    heavy = session(2, *sets(190, 6, 6, 6))  # (190, 18)
    light = session(1, *sets(185, 10, 10, 10))  # (185, 30)
    assert not is_stalled([heavy, light], 1)
    assert is_stalled([light, heavy], 1)


# --- warnings ------------------------------------------------------------------


def test_no_history_warns_and_keeps_the_routine() -> None:
    p = BodybuildingRule().next(CURRENT, [], SETTINGS)
    assert p.sets == CURRENT
    assert p.warning == "no sessions found in the last 6 workouts"


def test_bodyweight_exercise_is_left_unchanged() -> None:
    current = (ws(None, 10), ws(None, 10))
    p = plan(sets(185, 12, 12), current=current)
    assert p.sets == current
    assert p.warning is not None


# --- shape of the result -----------------------------------------------------


def test_set_count_and_types_are_kept() -> None:
    current = (ws(185, 10), ws(185, 10), ws(185, 10, type="failure"))
    p = plan(sets(185, 12, 12, 12), current=current)
    assert [s.type for s in p.sets] == ["normal", "normal", "failure"]
