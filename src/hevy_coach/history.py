"""Select recent sessions of one exercise (SPEC §7)."""

import dataclasses
from collections.abc import Sequence

from hevy_coach.models import Session, Workout


def recent_sessions(
    workouts: Sequence[Workout], template_id: str, lookback: int
) -> list[Session]:
    """Up to lookback sessions of one exercise, newest first, warm-ups removed.

    Matches on exercise_template_id across all workouts, so history logged under
    another routine, or before a rename, still counts. A session left with no working
    sets is skipped.
    """
    found: list[Session] = []
    for workout in workouts:
        for session in workout.sessions:
            if session.exercise_template_id != template_id:
                continue
            working = tuple(s for s in session.sets if s.is_working)
            if working:
                found.append(dataclasses.replace(session, sets=working))
    found.sort(key=lambda s: s.start_time, reverse=True)
    return found[:lookback]
