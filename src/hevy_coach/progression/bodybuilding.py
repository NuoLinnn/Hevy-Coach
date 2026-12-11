"""Bodybuilding mode: double progression with a stall deload (SPEC §8.1).

Decisions look only at the heaviest set, in the routine and in the newest session.
A change then moves every working set by the same step, so back-off sets keep their
gap below the top set (200/190/180 lb -> 205/195/185 lb).
"""

from collections.abc import Callable, Sequence

from hevy_coach.models import BodybuildingSettings, Prescription, Session, WorkSet
from hevy_coach.progression.base import heaviest
from hevy_coach.units import round_to_plate


def score(session: Session) -> tuple[float, int]:
    """(top weight, total reps of the working sets at that weight).

    Tuples compare in order, so a heavier top weight always beats more reps.
    """
    weights = [s.weight_lb for s in session.sets if s.weight_lb is not None]
    top = max(weights, default=0.0)
    reps = sum(s.reps or 0 for s in session.sets if (s.weight_lb or 0.0) == top)
    return top, reps


def is_stalled(history: Sequence[Session], n: int) -> bool:
    """True if each of the newest n sessions scored no better than the one before it."""
    if len(history) < n + 1:
        return False
    return all(score(history[i]) <= score(history[i + 1]) for i in range(n))


def _reached(top: WorkSet | None, reps: int, weight: float) -> bool:
    """Did the session's heaviest set reach reps at no less than weight?"""
    return (
        top is not None
        and top.reps is not None
        and top.reps >= reps
        and (top.weight_lb or 0.0) >= weight
    )


def _every_set(
    current: Sequence[WorkSet],
    weight: Callable[[float], float],
    reps: Callable[[int | None], int | None],
) -> tuple[WorkSet, ...]:
    """Apply the same step to every working set, keeping each set's type.
    A set with no weight (bodyweight) keeps no weight."""
    return tuple(
        WorkSet(s.type, None if s.weight_lb is None else weight(s.weight_lb), reps(s.reps))
        for s in current
    )


class BodybuildingRule:
    def next(
        self,
        current: Sequence[WorkSet],
        history: Sequence[Session],
        settings: BodybuildingSettings,
    ) -> Prescription:
        unchanged = tuple(current)
        if not history:
            return Prescription(
                unchanged,
                "no change",
                f"no sessions found in the last {settings.lookback_sessions} workouts",
            )
        target = heaviest(current)
        if target is None or target.weight_lb is None or target.reps is None:
            return Prescription(
                unchanged, "no change", "no weight or rep target in the routine"
            )
        w, t = target.weight_lb, target.reps
        top = heaviest(history[0].sets)

        def plate(lb: float) -> float:
            return round_to_plate(lb, settings.plate_increment_lb)

        if is_stalled(history, settings.stall_sessions):
            return Prescription(
                _every_set(
                    current,
                    lambda lb: plate(lb * (1 - settings.deload_pct / 100)),
                    lambda _: settings.rep_min,
                ),
                f"deload after {settings.stall_sessions} stalls",
            )
        if _reached(top, settings.rep_max, w):
            return Prescription(
                _every_set(
                    current,
                    lambda lb: plate(lb + settings.increment_lb),
                    lambda _: settings.rep_min,
                ),
                "top of range",
            )
        if _reached(top, t, w):
            return Prescription(
                _every_set(
                    current,
                    lambda lb: lb,
                    lambda reps: min((t if reps is None else reps) + 1, settings.rep_max),
                ),
                "+1 rep",
            )
        return Prescription(unchanged, "no change")
