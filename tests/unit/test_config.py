"""load_config (SPEC §3)."""

from pathlib import Path
from textwrap import dedent

import pytest

from hevy_coach.config import ConfigError, load_config
from hevy_coach.models import BodybuildingSettings, PowerliftingSettings

EXAMPLE = Path(__file__).parents[2] / "hevy-coach.example.toml"


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "hevy-coach.toml"
    path.write_text(dedent(text))
    return path


def load(tmp_path: Path, text: str):
    return load_config(write(tmp_path, text))


# --- the example file (same as SPEC §3) ---------------------------------------


def test_example_file_loads() -> None:
    config = load_config(EXAMPLE)
    push, squat = config.routines["Push A"], config.routines["Squat Day"]

    assert push.settings == BodybuildingSettings(
        rep_min=8, rep_max=12, increment_lb=5, stall_sessions=3, deload_pct=10
    )
    lateral = push.settings_for("Lateral Raise (Dumbbell)")
    assert isinstance(lateral, BodybuildingSettings)
    assert (lateral.rep_min, lateral.rep_max) == (12, 15)
    assert lateral.stall_sessions == 3  # inherited from the routine
    assert push.settings_for("Bench Press (Barbell)") is push.settings

    assert squat.settings == PowerliftingSettings(
        target_reps=3, target_rpe=8.0, backoff_reps=3, backoff_drop_pct=10,
        drop_sessions=2, deload_pct=10,
    )
    leg_ext = squat.settings_for("Leg Extension (Machine)")
    assert isinstance(leg_ext, BodybuildingSettings)  # override switched the mode
    assert (leg_ext.rep_min, leg_ext.rep_max) == (10, 15)


# --- resolution order: exercise -> routine -> [defaults] -> built-in ---------


def test_precedence(tmp_path: Path) -> None:
    config = load(tmp_path, """
        [defaults]
        deload_pct = 10
        plate_increment_lb = 2.5
        [routines.A]
        mode = "bodybuilding"
        rep_min = 8
        rep_max = 12
        deload_pct = 12
        [routines.A.exercises.Curl]
        deload_pct = 15
    """)
    a = config.routines["A"]
    assert a.settings.deload_pct == 12
    assert a.settings_for("Curl").deload_pct == 15
    assert a.settings.plate_increment_lb == 2.5
    assert a.settings_for("Curl").plate_increment_lb == 2.5


def test_built_in_defaults(tmp_path: Path) -> None:
    config = load(tmp_path, """
        [routines.A]
        mode = "bodybuilding"
        rep_min = 8
        rep_max = 12
    """)
    s = config.routines["A"].settings
    assert isinstance(s, BodybuildingSettings)
    assert (s.increment_lb, s.stall_sessions, s.deload_pct) == (5, 3, 10)
    assert (s.plate_increment_lb, s.lookback_sessions) == (5, 6)


def test_backoff_reps_defaults_to_target_reps(tmp_path: Path) -> None:
    config = load(tmp_path, """
        [routines.S]
        mode = "powerlifting"
        target_reps = 5
        target_rpe = 7.5
    """)
    s = config.routines["S"].settings
    assert isinstance(s, PowerliftingSettings)
    assert s.backoff_reps == 5


def test_whole_numbers_become_floats(tmp_path: Path) -> None:
    config = load(tmp_path, """
        [routines.S]
        mode = "powerlifting"
        target_reps = 3
        target_rpe = 8
    """)
    s = config.routines["S"].settings
    assert isinstance(s, PowerliftingSettings)
    assert isinstance(s.target_rpe, float)


def test_mode_can_come_from_defaults(tmp_path: Path) -> None:
    config = load(tmp_path, """
        [defaults]
        mode = "bodybuilding"
        [routines.A]
        rep_min = 8
        rep_max = 12
    """)
    assert config.routines["A"].settings.mode == "bodybuilding"


def test_switching_mode_does_not_inherit_other_mode_keys(tmp_path: Path) -> None:
    config = load(tmp_path, """
        [routines.S]
        mode = "powerlifting"
        target_reps = 3
        target_rpe = 8
        deload_pct = 20
        [routines.S.exercises."Leg Curl"]
        mode = "bodybuilding"
        rep_min = 10
        rep_max = 15
    """)
    leg = config.routines["S"].settings_for("Leg Curl")
    assert isinstance(leg, BodybuildingSettings)
    assert leg.deload_pct == 20  # shared keys are still inherited


def test_empty_file_has_no_routines(tmp_path: Path) -> None:
    assert load(tmp_path, "").routines == {}


# --- errors ------------------------------------------------------------------

BB = 'mode = "bodybuilding"\nrep_min = 8\nrep_max = 12\n'
PL = 'mode = "powerlifting"\ntarget_reps = 3\ntarget_rpe = 8\n'


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.toml")


def test_invalid_toml(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="invalid TOML"):
        load(tmp_path, "[routines.A\nmode = 1")


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[routines.A]\n" + BB + "rep_mx = 12\n", "unknown setting 'rep_mx'"),
        ("[routine.A]\n" + BB, r"unknown section \[routine\]"),
        ('[routines.A]\nmode = "crossfit"\n', "unknown mode 'crossfit'"),
        ("[routines.A]\nrep_min = 8\nrep_max = 12\n", "missing required setting 'mode'"),
        ('[routines.A]\nmode = "bodybuilding"\nrep_min = 8\n', "'rep_max'"),
        ('[routines.A]\nmode = "powerlifting"\ntarget_reps = 3\n', "'target_rpe'"),
        ('[routines.A]\nmode = "bodybuilding"\nrep_min = 12\nrep_max = 8\n', "rep_max"),
        ("[routines.A]\n" + PL.replace("= 8\n", "= 8.25\n"), "target_rpe must be from 7"),
        ("[routines.A]\n" + PL.replace("target_reps = 3", "target_reps = 12"), "target_reps"),
        ("[routines.A]\n" + BB + "deload_pct = 60\n", "deload_pct must be between"),
        ("[routines.A]\n" + BB + "lookback_sessions = 1\n", "lookback_sessions must be"),
        ("[routines.A]\n" + BB + "increment_lb = true\n", "increment_lb must be a number"),
        ("[routines.A]\n" + BB + 'stall_sessions = "3"\n', "stall_sessions must be a whole"),
        ("[routines.A]\n" + BB + "stall_sessions = 2.5\n", "stall_sessions must be a whole"),
        ("[routines.A]\n" + BB + "target_reps = 3\n", "'target_reps' does not apply to bodybuilding"),
        (
            "[routines.A]\n" + BB + '[routines.A.exercises."Squat"]\ntarget_rpe = 8\n',
            "'target_rpe' does not apply to bodybuilding",
        ),
        ("[defaults]\nrep_mx = 1\n", r"\[defaults\]: unknown setting"),
        ('routines = "A"\n', "routines must be a table"),
        ("[routines.A]\n" + BB + "exercises = 3\n", "exercises must be a table"),
    ],
)
def test_errors_name_the_problem(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        load(tmp_path, text)


def test_error_says_where(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match=r'routines\."Push A"\.exercises\."Curl"'):
        load(tmp_path, '[routines."Push A"]\n' + BB +
             '[routines."Push A".exercises."Curl"]\nrep_min = 0\n')
