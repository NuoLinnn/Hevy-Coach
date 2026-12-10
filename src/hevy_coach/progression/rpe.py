"""RPE percentage table and estimated 1RM (SPEC §8.2).

Source of the table: RTS RPE to %1RM chart, as given in
https://liftvault.com/programs/powerlifting/rts-general-intermediate-program-spreadsheet/
"""

import math
from typing import Final

SOURCE: Final = (
    "https://liftvault.com/programs/powerlifting/rts-general-intermediate-program-spreadsheet/"
)

MIN_REPS: Final = 1
MAX_REPS: Final = 11
MIN_RPE: Final = 7
MAX_RPE: Final = 10

# RPE -> fraction of 1RM for 1, 2, ..., 11 reps.
RPE_TABLE: Final[dict[int, tuple[float, ...]]] = {
    7: (0.88, 0.82, 0.80, 0.74, 0.74, 0.68, 0.66, 0.64, 0.62, 0.60, 0.58),
    8: (0.91, 0.88, 0.82, 0.80, 0.77, 0.71, 0.68, 0.66, 0.64, 0.62, 0.60),
    9: (0.95, 0.91, 0.89, 0.82, 0.80, 0.74, 0.71, 0.68, 0.66, 0.64, 0.62),
    10: (1.00, 0.95, 0.92, 0.88, 0.82, 0.80, 0.74, 0.71, 0.68, 0.66, 0.64),
}


def rpe_percent(reps: int, rpe: float) -> float:
    """Fraction of 1RM for reps @ rpe, e.g. rpe_percent(3, 8) == 0.82.

    The chart only has whole RPEs. A half RPE (7.5, 8.5, 9.5) is the average of the
    two rows around it. Anything outside reps 1-11, RPE 7-10 in steps of 0.5 raises
    ValueError.
    """
    if not MIN_REPS <= reps <= MAX_REPS:
        raise ValueError(f"reps must be {MIN_REPS}-{MAX_REPS} for the RPE table, got {reps}")
    if not MIN_RPE <= rpe <= MAX_RPE or not (rpe * 2).is_integer():
        raise ValueError(
            f"RPE must be {MIN_RPE}-{MAX_RPE} in steps of 0.5 for the RPE table, got {rpe}"
        )
    below, above = RPE_TABLE[math.floor(rpe)], RPE_TABLE[math.ceil(rpe)]
    return (below[reps - 1] + above[reps - 1]) / 2


def e1rm(weight_lb: float, reps: int, rpe: float) -> float:
    """Estimated 1RM: weight / rpe_percent(reps, rpe)."""
    return weight_lb / rpe_percent(reps, rpe)
