"""Powerlifting mode: RPE top set, back-off sets, e1RM deload (SPEC §8.2)."""

from collections.abc import Sequence

from hevy_coach.models import Prescription, PowerliftingSettings, Session, WorkSet
from hevy_coach.progression.base import heaviest
from hevy_coach.progression.rpe import e1rm, rpe_percent
from hevy_coach.units import round_to_plate


def top_set(session: Session) -> WorkSet | None:
    """The heaviest working set; on a tie, the earlier one."""
    return heaviest(session.sets)


def session_e1rm(session: Session) -> float | None:
    """e1RM of the session's top set, or None if it has no usable weight/reps/RPE."""
    top = top_set(session)
    if top is None or top.weight_lb is None or top.reps is None or top.rpe is None:
        return None
    try:
        return e1rm(top.weight_lb, top.reps, top.rpe)
    except ValueError:  # outside the RPE table
        return None


def is_dropping(e1rms: Sequence[float], n: int) -> bool:
    """True if each of the newest n values is strictly lower than the one before it."""
    if len(e1rms) < n + 1:
        return False
    return all(e1rms[i] < e1rms[i + 1] for i in range(n))


def _why_unusable(session: Session) -> str:
    top = top_set(session)
    if top is None or top.reps is None:
        return "top set has no weight or reps"
    if top.rpe is None:
        return "top set has no RPE logged"
    return "outside RPE table"


class PowerliftingRule:
    def next(
        self,
        current: Sequence[WorkSet],
        history: Sequence[Session],
        settings: PowerliftingSettings,
    ) -> Prescription:
        unchanged = tuple(current)
        if not history:
            return Prescription(
                unchanged,
                "no change",
                f"no sessions found in the last {settings.lookback_sessions} workouts",
            )
        if not current:
            return Prescription(unchanged, "no change", "no sets in the routine")
        newest = history[0]
        latest = session_e1rm(newest)
        if latest is None:
            # report.py puts the exercise name in front of every warning.
            return Prescription(unchanged, "no change", _why_unusable(newest))

        series = [e for s in history if (e := session_e1rm(s)) is not None]
        target = latest * rpe_percent(settings.target_reps, settings.target_rpe)
        reason = f"e1RM {latest:.1f} lb"
        if is_dropping(series, settings.drop_sessions):
            target *= 1 - settings.deload_pct / 100
            reason = f"deload after {settings.drop_sessions} e1RM drops"

        top_weight = round_to_plate(target, settings.plate_increment_lb)
        backoff_weight = round_to_plate(
            top_weight * (1 - settings.backoff_drop_pct / 100),
            settings.plate_increment_lb,
        )
        top, *backoffs = current
        return Prescription(
            (
                WorkSet(top.type, top_weight, settings.target_reps, settings.target_rpe),
                *(WorkSet(s.type, backoff_weight, settings.backoff_reps) for s in backoffs),
            ),
            reason,
        )
