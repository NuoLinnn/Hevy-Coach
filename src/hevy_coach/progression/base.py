"""The Rule protocol that every training mode implements (SPEC §8), and helpers
both modes share."""

from collections.abc import Sequence
from typing import Protocol

from hevy_coach.models import Prescription, Session, Settings, WorkSet


def heaviest(sets: Sequence[WorkSet]) -> WorkSet | None:
    """The heaviest set with a weight; on a tie, the earlier one (max keeps the first)."""
    weighted = [s for s in sets if s.weight_lb is not None]
    return max(weighted, key=lambda s: s.weight_lb or 0.0, default=None)


class Rule[S: Settings](Protocol):
    def next(
        self,
        current: Sequence[WorkSet],
        history: Sequence[Session],
        settings: S,
    ) -> Prescription:
        """The next working sets, given the routine's current working sets and
        recent sessions (newest first). Pure: no I/O, inputs are not changed."""
        ...
