"""Render a Plan as the before/after table (SPEC §2.3)."""

from collections.abc import Sequence
from itertools import groupby

from hevy_coach.models import Plan, WorkSet

HEADERS = ("Exercise", "Mode", "Before", "After", "Why")
GAP = "  "


def format_weight(lb: float | None) -> str:
    if lb is None:
        return "bodyweight"
    return f"{lb:g} lb"


def format_sets(sets: Sequence[WorkSet]) -> str:
    """Runs of equal sets: "3 × 10 @ 185 lb", or "1 × 3 @ 315 lb, 3 × 3 @ 285 lb"."""
    if not sets:
        return "-"
    groups = groupby(sets, key=lambda s: (s.reps, s.weight_lb))
    return ", ".join(
        f"{len(list(run))} × {'?' if reps is None else reps} @ {format_weight(weight)}"
        for (reps, weight), run in groups
    )


def _modes(plan: Plan) -> str:
    seen = dict.fromkeys(ep.mode for ep in plan.exercises)  # ordered, no repeats
    return " + ".join(seen) or "no exercises"


def render(plan: Plan, applied: bool) -> str:
    """The table and any warnings, ready to print."""
    rows = [HEADERS] + [
        (
            ep.exercise_title,
            ep.mode,
            format_sets(ep.before),
            format_sets(ep.after.sets),
            ep.after.reason,
        )
        for ep in plan.exercises
    ]
    widths = [max(len(row[i]) for row in rows) for i in range(len(HEADERS))]
    lines = [
        GAP.join(cell.ljust(w) for cell, w in zip(row, widths, strict=True)).rstrip()
        for row in rows
    ]

    left = f"Routine: {plan.routine.title} ({_modes(plan)})"
    right = "APPLIED" if applied else "DRY RUN: nothing sent"
    table_width = max(len(line) for line in lines)
    pad = max(table_width - len(left) - len(right), len(GAP))
    out = [left + " " * pad + right, *lines]

    warnings = [ep for ep in plan.exercises if ep.after.warning]
    if warnings:
        out.append("")
        out.extend(
            f"warning: {ep.exercise_title}: {ep.after.warning}; left unchanged"
            for ep in warnings
        )
    return "\n".join(out) + "\n"
