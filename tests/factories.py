"""Small builders for model objects, so rule tests can show their data inline.

Every weight is in lb, like the rest of the core.
"""

from datetime import UTC, datetime, timedelta

from hevy_coach.models import Session, SetType, Workout, WorkSet

START = datetime(2026, 11, 1, 18, 0, tzinfo=UTC)


def ws(
    weight_lb: float | None,
    reps: int | None,
    rpe: float | None = None,
    type: SetType = "normal",
) -> WorkSet:
    return WorkSet(type=type, weight_lb=weight_lb, reps=reps, rpe=rpe)


def warmup(weight_lb: float, reps: int) -> WorkSet:
    return ws(weight_lb, reps, type="warmup")


def sets(weight_lb: float, *reps: int, rpe: float | None = None) -> tuple[WorkSet, ...]:
    """sets(185, 10, 10, 9) -> three working sets at 185 lb."""
    return tuple(ws(weight_lb, r, rpe) for r in reps)


def session(
    day: int,
    *work: WorkSet,
    title: str = "Bench Press (Barbell)",
    template_id: str = "TPL-BENCH",
) -> Session:
    """A session `day` days after START. A larger day means a newer session."""
    return Session(
        exercise_title=title,
        exercise_template_id=template_id,
        start_time=START + timedelta(days=day),
        sets=tuple(work),
    )


def workout(day: int, *sessions: Session, title: str = "Workout") -> Workout:
    return Workout(
        id=f"workout-day-{day}",
        title=title,
        start_time=START + timedelta(days=day),
        sessions=tuple(sessions),
    )
