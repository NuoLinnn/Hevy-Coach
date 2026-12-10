"""Load and validate hevy-coach.toml (SPEC §3)."""

import tomllib
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, get_args

from hevy_coach.models import (
    BodybuildingSettings,
    Config,
    Mode,
    PowerliftingSettings,
    RoutineConfig,
    Settings,
)

MODES: frozenset[str] = frozenset(get_args(Mode))

SHARED_KEYS = frozenset({"plate_increment_lb", "lookback_sessions", "deload_pct"})
MODE_KEYS: dict[str, frozenset[str]] = {
    "bodybuilding": SHARED_KEYS
    | {"rep_min", "rep_max", "increment_lb", "stall_sessions"},
    "powerlifting": SHARED_KEYS
    | {"target_reps", "target_rpe", "backoff_drop_pct", "backoff_reps", "drop_sessions"},
}
REQUIRED: dict[str, tuple[str, ...]] = {
    "bodybuilding": ("rep_min", "rep_max"),
    "powerlifting": ("target_reps", "target_rpe"),
}
ALL_KEYS = MODE_KEYS["bodybuilding"] | MODE_KEYS["powerlifting"] | {"mode"}

# key -> (int or float, check, the rule as shown to the user)  (SPEC §3.1)
RULES: dict[str, tuple[type, Callable[[float], bool], str]] = {
    "plate_increment_lb": (float, lambda x: x > 0, "> 0"),
    "lookback_sessions": (int, lambda x: x >= 2, ">= 2"),
    "deload_pct": (float, lambda x: 0 < x < 50, "between 0 and 50"),
    "rep_min": (int, lambda x: x >= 1, ">= 1"),
    "rep_max": (int, lambda x: x >= 1, ">= 1"),
    "increment_lb": (float, lambda x: x > 0, "> 0"),
    "stall_sessions": (int, lambda x: x >= 1, ">= 1"),
    "target_reps": (int, lambda x: 1 <= x <= 11, "from 1 to 11"),  # the RPE table
    "target_rpe": (
        float,
        lambda x: 7 <= x <= 10 and (x * 2).is_integer(),
        "from 7 to 10 in steps of 0.5",
    ),
    "backoff_drop_pct": (float, lambda x: 0 <= x < 50, "at least 0 and below 50"),
    "backoff_reps": (int, lambda x: x >= 1, ">= 1"),
    "drop_sessions": (int, lambda x: x >= 1, ">= 1"),
}


class ConfigError(Exception):
    """A missing file, invalid TOML, unknown mode or key, or a bad value."""


def _check_value(where: str, key: str, value: Any) -> None:
    if key == "mode":
        if value not in MODES:
            raise ConfigError(
                f"{where}: unknown mode {value!r} (use 'bodybuilding' or 'powerlifting')"
            )
        return
    kind, ok, rule = RULES[key]
    number = (int, float) if kind is float else int
    if isinstance(value, bool) or not isinstance(value, number):
        what = "a number" if kind is float else "a whole number"
        raise ConfigError(f"{where}: {key} must be {what}, got {value!r}")
    if not ok(value):
        raise ConfigError(f"{where}: {key} must be {rule}, got {value}")


def _check_table(where: str, table: Any) -> dict[str, Any]:
    """Check one TOML table's keys and values, and return it."""
    if not isinstance(table, dict):
        raise ConfigError(f"{where} must be a table")
    for key, value in table.items():
        if key not in ALL_KEYS:
            raise ConfigError(f"{where}: unknown setting '{key}'")
        _check_value(where, key, value)
    return table


def _check_mode_keys(where: str, table: Mapping[str, Any], mode: str) -> None:
    for key in table:
        if key != "mode" and key not in MODE_KEYS[mode]:
            raise ConfigError(f"{where}: '{key}' does not apply to {mode} mode")


def _resolve(where: str, mode: str, *layers: Mapping[str, Any]) -> Settings:
    """Merge layers (lowest priority first), keeping only keys for this mode."""
    merged: dict[str, Any] = {}
    for layer in layers:
        merged.update((k, v) for k, v in layer.items() if k in MODE_KEYS[mode])
    for key in REQUIRED[mode]:
        if key not in merged:
            raise ConfigError(f"{where}: missing required setting '{key}' for {mode} mode")
    # Types were checked per key in _check_value; float keys may be written as ints.
    values: dict[str, Any] = {
        k: float(v) if RULES[k][0] is float else v for k, v in merged.items()
    }

    if mode == "bodybuilding":
        if values["rep_max"] < values["rep_min"]:
            raise ConfigError(
                f"{where}: rep_max ({values['rep_max']}) must be >= rep_min "
                f"({values['rep_min']})"
            )
        return BodybuildingSettings(**values)
    values.setdefault("backoff_reps", values["target_reps"])
    return PowerliftingSettings(**values)


def load_config(path: Path) -> Config:
    """Read the TOML file at path and resolve every routine's settings."""
    try:
        with path.open("rb") as f:
            data = tomllib.load(f)
    except FileNotFoundError:
        raise ConfigError(f"config file not found: {path}") from None
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc.strerror}") from None
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: invalid TOML: {exc}") from None

    for section in data:
        if section not in ("defaults", "routines"):
            raise ConfigError(f"unknown section [{section}] (use [defaults] and [routines.\"...\"])")
    defaults = _check_table("[defaults]", data.get("defaults", {}))
    routines_table = data.get("routines", {})
    if not isinstance(routines_table, dict):
        raise ConfigError("routines must be a table")

    routines: dict[str, RoutineConfig] = {}
    for name, routine in routines_table.items():
        where = f'routines."{name}"'
        if not isinstance(routine, dict):
            raise ConfigError(f"{where} must be a table")
        overrides = routine.get("exercises", {})
        own = _check_table(where, {k: v for k, v in routine.items() if k != "exercises"})
        mode = own.get("mode", defaults.get("mode"))
        if mode is None:
            raise ConfigError(f"{where}: missing required setting 'mode'")
        _check_mode_keys(where, own, mode)
        settings = _resolve(where, mode, defaults, own)

        if not isinstance(overrides, dict):
            raise ConfigError(f"{where}.exercises must be a table")
        exercises: dict[str, Settings] = {}
        for title, override in overrides.items():
            ex_where = f'{where}.exercises."{title}"'
            ex_own = _check_table(ex_where, override)
            ex_mode = ex_own.get("mode", mode)
            _check_mode_keys(ex_where, ex_own, ex_mode)
            # Routine keys for another mode are not inherited when the mode switches.
            exercises[title] = _resolve(ex_where, ex_mode, defaults, own, ex_own)

        routines[name] = RoutineConfig(settings=settings, exercises=exercises)
    return Config(routines=routines)
