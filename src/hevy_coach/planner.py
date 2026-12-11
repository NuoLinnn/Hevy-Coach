"""Build a Plan for a routine and turn it into an updated Routine (SPEC §9)."""

import dataclasses
from collections.abc import Sequence

from hevy_coach.history import recent_sessions
from hevy_coach.models import (
    BodybuildingSettings,
    ExercisePlan,
    Plan,
    Prescription,
    Routine,
    RoutineConfig,
    RoutineExercise,
    Workout,
    WorkSet,
)
from hevy_coach.progression.bodybuilding import BodybuildingRule
from hevy_coach.progression.powerlifting import PowerliftingRule


def _plan_exercise(
    exercise: RoutineExercise, workouts: Sequence[Workout], config: RoutineConfig
) -> ExercisePlan:
    settings = config.settings_for(exercise.exercise_title)
    working = tuple(s for s in exercise.sets if s.is_working)
    history = recent_sessions(
        workouts, exercise.exercise_template_id, settings.lookback_sessions
    )
    after: Prescription
    if isinstance(settings, BodybuildingSettings):
        after = BodybuildingRule().next(working, history, settings)
    else:
        after = PowerliftingRule().next(working, history, settings)
    return ExercisePlan(exercise.exercise_title, settings.mode, working, after)


def make_plan(
    routine: Routine, workouts: Sequence[Workout], config: RoutineConfig
) -> Plan:
    """Pick each exercise's rule by mode and compute its next prescription."""
    return Plan(
        routine=routine,
        exercises=tuple(_plan_exercise(ex, workouts, config) for ex in routine.exercises),
    )


def _replace_working(sets: Sequence[WorkSet], new: Sequence[WorkSet]) -> tuple[WorkSet, ...]:
    """Put the new working sets where the old ones were; warm-ups stay in place."""
    replacements = iter(new)
    return tuple(next(replacements) if s.is_working else s for s in sets)


def apply_plan(plan: Plan) -> Routine:
    """The new Routine to send with put_routine: only working sets change."""
    exercises = tuple(
        dataclasses.replace(ex, sets=_replace_working(ex.sets, ep.after.sets))
        for ex, ep in zip(plan.routine.exercises, plan.exercises, strict=True)
    )
    return dataclasses.replace(plan.routine, exercises=exercises)
