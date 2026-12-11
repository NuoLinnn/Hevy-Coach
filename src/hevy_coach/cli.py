"""Command-line entry point: hevy-coach plan --routine NAME [--apply] (SPEC §2)."""

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from hevy_coach import __version__
from hevy_coach.client import HevyAPIError, HevyClient
from hevy_coach.config import ConfigError, load_config
from hevy_coach.planner import apply_plan, make_plan
from hevy_coach.report import render

EXIT_OK = 0
EXIT_CONFIG = 1
EXIT_API = 2
EXIT_NOT_FOUND = 3

# How many recent workouts to read (3 pages). Each exercise then uses its newest
# lookback_sessions sessions from these.
WORKOUTS_TO_FETCH = 30


class CliError(Exception):
    def __init__(self, message: str, code: int) -> None:
        super().__init__(message)
        self.code = code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hevy-coach",
        description="Plan the next weights and reps for a Hevy routine.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    plan = sub.add_parser("plan", help="plan the next session of a routine")
    plan.add_argument("--routine", required=True, help="Hevy routine title")
    plan.add_argument(
        "--config",
        type=Path,
        default=Path("hevy-coach.toml"),
        help="configuration file (default: ./hevy-coach.toml)",
    )
    plan.add_argument(
        "--apply", action="store_true", help="update the routine in Hevy"
    )
    return parser


def plan_command(routine_title: str, config_path: Path, apply: bool) -> str:
    """Run `plan` and return the report. Raises CliError with the exit code."""
    try:
        config = load_config(config_path)
    except ConfigError as exc:
        raise CliError(str(exc), EXIT_CONFIG) from None
    routine_config = config.routines.get(routine_title)
    if routine_config is None:
        raise CliError(
            f"routine '{routine_title}' is not in {config_path}", EXIT_NOT_FOUND
        )
    api_key = os.environ.get("HEVY_API_KEY")
    if not api_key:
        raise CliError("HEVY_API_KEY is not set", EXIT_API)

    client = HevyClient(api_key)
    try:
        routines = client.get_routines()
        routine = next((r for r in routines if r.title == routine_title), None)
        if routine is None:
            names = ", ".join(sorted(r.title for r in routines)) or "none"
            raise CliError(
                f"no routine named '{routine_title}' in Hevy (found: {names})",
                EXIT_NOT_FOUND,
            )
        plan = make_plan(routine, client.get_workouts(WORKOUTS_TO_FETCH), routine_config)
        if apply:
            client.put_routine(apply_plan(plan))
    except HevyAPIError as exc:
        raise CliError(str(exc), EXIT_API) from None
    return render(plan, applied=apply)


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "plan":
        try:
            print(plan_command(args.routine, args.config, args.apply), end="")
        except CliError as exc:
            print(f"hevy-coach: error: {exc}", file=sys.stderr)
            return exc.code
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
