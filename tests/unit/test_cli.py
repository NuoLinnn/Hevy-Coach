"""The command line, end to end with HTTP mocked (SPEC §2).

Golden files: tests/golden/*.txt hold the exact expected output. To regenerate them
after an intended change to the output, run `UPDATE_GOLDEN=1 uv run pytest`, then
check the diff by hand before committing.
"""

import json
import os
from pathlib import Path

import pytest
from pytest_httpx import HTTPXMock

from hevy_coach import __version__
from hevy_coach.cli import build_parser, main
from hevy_coach.client import BASE_URL
from tests.conftest import load_api_fixture
from tests.unit.test_config import EXAMPLE

GOLDEN = Path(__file__).parents[1] / "golden"
ROUTINES_URL = f"{BASE_URL}/v1/routines?page=1&pageSize=10"


# --- argument parsing --------------------------------------------------------


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_plan_defaults() -> None:
    args = build_parser().parse_args(["plan", "--routine", "Push A"])
    assert args.routine == "Push A"
    assert args.apply is False
    assert str(args.config) == "hevy-coach.toml"


def test_plan_requires_routine() -> None:
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(["plan"])
    assert exc.value.code == 2


# --- end to end ----------------------------------------------------------------


@pytest.fixture
def api(httpx_mock: HTTPXMock, monkeypatch: pytest.MonkeyPatch) -> HTTPXMock:
    """A fake Hevy API serving the fixtures, and a fake key."""
    monkeypatch.setenv("HEVY_API_KEY", "test-key")
    httpx_mock.add_response(url=ROUTINES_URL, json=load_api_fixture("routines_page1"))
    for page in (1, 2):
        httpx_mock.add_response(
            url=f"{BASE_URL}/v1/workouts?page={page}&pageSize=10",
            json=load_api_fixture(f"workouts_page{page}"),
        )
    return httpx_mock


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = main(["plan", "--config", str(EXAMPLE), *args])
    out, err = capsys.readouterr()
    return code, out, err


def check_golden(name: str, actual: str) -> None:
    path = GOLDEN / f"{name}.txt"
    if os.environ.get("UPDATE_GOLDEN"):
        path.write_text(actual, encoding="utf-8")
    assert actual == path.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("routine", "golden"), [("Push A", "push_a"), ("Squat Day", "squat_day")]
)
def test_dry_run_matches_golden(
    api: HTTPXMock, capsys: pytest.CaptureFixture[str], routine: str, golden: str
) -> None:
    code, out, err = run(capsys, "--routine", routine)
    assert (code, err) == (0, "")
    check_golden(golden, out)
    # No PUT was registered, so a PUT would already have failed the test; be explicit.
    assert api.get_requests(method="PUT") == []


def test_apply_sends_exactly_one_put(
    api: HTTPXMock, capsys: pytest.CaptureFixture[str]
) -> None:
    api.add_response(method="PUT", url=f"{BASE_URL}/v1/routines/routine-push-a", json={})
    code, out, _ = run(capsys, "--routine", "Push A", "--apply")

    assert code == 0
    assert out.splitlines()[0].endswith("APPLIED")
    [put] = api.get_requests(method="PUT")
    incline = json.loads(put.content)["routine"]["exercises"][1]
    assert [s["reps"] for s in incline["sets"]] == [8, 8, 8]
    assert incline["sets"][0]["weight_kg"] == pytest.approx(29.4835, abs=1e-3)  # 65 lb


def test_failed_put_is_not_reported_as_applied(
    api: HTTPXMock, capsys: pytest.CaptureFixture[str]
) -> None:
    api.add_response(method="PUT", status_code=500)
    code, out, err = run(capsys, "--routine", "Push A", "--apply")
    assert code == 2
    assert out == ""
    assert err == "hevy-coach: error: the Hevy API returned HTTP 500\n"


# --- errors and exit codes (SPEC §2.2) ---------------------------------------


def test_missing_config_is_exit_1(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    code = main(["plan", "--routine", "Push A", "--config", str(tmp_path / "none.toml")])
    _, err = capsys.readouterr()
    assert code == 1
    assert err.startswith("hevy-coach: error: config file not found")


def test_routine_not_in_config_is_exit_3(capsys: pytest.CaptureFixture[str]) -> None:
    code, _, err = run(capsys, "--routine", "Leg Day")
    assert code == 3
    assert "'Leg Day' is not in" in err


def test_routine_not_in_hevy_is_exit_3(
    httpx_mock: HTTPXMock,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("HEVY_API_KEY", "test-key")
    httpx_mock.add_response(url=ROUTINES_URL, json=load_api_fixture("routines_page1"))
    config = tmp_path / "c.toml"
    config.write_text('[routines."Leg Day"]\nmode = "bodybuilding"\nrep_min = 8\nrep_max = 12\n')

    code = main(["plan", "--routine", "Leg Day", "--config", str(config)])
    _, err = capsys.readouterr()
    assert code == 3
    assert "no routine named 'Leg Day' in Hevy (found: Push A, Squat Day)" in err


def test_missing_key_is_exit_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("HEVY_API_KEY", raising=False)
    code, _, err = run(capsys, "--routine", "Push A")
    assert (code, err) == (2, "hevy-coach: error: HEVY_API_KEY is not set\n")


def test_bad_key_is_exit_2_with_one_line(
    httpx_mock: HTTPXMock,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("HEVY_API_KEY", "secret-bad-key")
    httpx_mock.add_response(url=ROUTINES_URL, status_code=401)
    code, out, err = run(capsys, "--routine", "Push A")
    assert code == 2
    assert out == ""
    assert err.count("\n") == 1 and "Traceback" not in err
    assert "HEVY_API_KEY" in err
    assert "secret-bad-key" not in out + err  # the key is never printed
