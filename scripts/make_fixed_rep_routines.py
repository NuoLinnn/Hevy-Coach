"""Copy Hevy routines into new ones with a fixed rep target on every set.

    HEVY_API_KEY=... uv run python scripts/make_fixed_rep_routines.py \\
        --copy "Push v2" "Push v3" --copy "Pull v2" "Pull v3" --copy "Legs v2" "Legs v3"

hevy-coach plans from a routine's fixed rep target, so Hevy rep ranges ("8-12") are
replaced by one number: a set with a rep range gets the START of the range (8-12 -> 8),
and a set that already has a fixed number keeps it. Weights, warm-ups, rest times,
notes and exercise order are copied unchanged. The original routines are never changed.

Without --create this is a dry run: it prints what it would create and sends GET
requests only. With --create it sends one POST /v1/routines per copy.
--from-file reads routines from a saved routines JSON (e.g. the recorded fixtures)
instead of the API, for a fully offline dry run.
"""

import argparse
import json
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import httpx

from hevy_coach.client import BASE_URL, EXERCISE_READ_ONLY_KEYS, PAGE_SIZE, READ_ONLY_KEYS
from hevy_coach.units import kg_to_lb


def fixed_rep_set(s: Mapping[str, Any]) -> dict[str, Any]:
    """One set without server-owned keys or rep_range; reps = range start if unset."""
    out = {k: v for k, v in s.items() if k not in READ_ONLY_KEYS and k != "rep_range"}
    rep_range = s.get("rep_range") or {}
    if out.get("reps") is None and rep_range.get("start") is not None:
        out["reps"] = rep_range["start"]
    return out


def to_fixed_rep_routine(routine: Mapping[str, Any], title: str) -> dict[str, Any]:
    """The POST body for a copy of routine called title. The input is not changed."""
    body = {k: v for k, v in routine.items() if k not in READ_ONLY_KEYS}
    body["title"] = title
    body["exercises"] = [
        {
            **{k: v for k, v in ex.items() if k not in EXERCISE_READ_ONLY_KEYS},
            "sets": [fixed_rep_set(s) for s in ex["sets"]],
        }
        for ex in routine["exercises"]
    ]
    return {"routine": body}


def describe(source: Mapping[str, Any], body: Mapping[str, Any]) -> list[str]:
    """One line per exercise: its working sets as reps @ lb, and any set left with no target.
    Names come from the source routine, because the body has no exercise titles."""
    lines = []
    for src, ex in zip(source["exercises"], body["routine"]["exercises"], strict=True):
        working = [s for s in ex["sets"] if s["type"] != "warmup"]
        sets = ", ".join(
            f"{'?' if s.get('reps') is None else s['reps']} @ "
            f"{'BW' if s.get('weight_kg') is None else f'{kg_to_lb(s["weight_kg"]):g} lb'}"
            for s in working
        )
        missing = sum(1 for s in working if s.get("reps") is None)
        warn = f"   !! {missing} set(s) still have no rep target" if missing else ""
        lines.append(f"  {src['title']}: {sets}{warn}")
    return lines


def fetch_routines(http: httpx.Client) -> list[dict[str, Any]]:
    routines: list[dict[str, Any]] = []
    page = 1
    while True:
        response = http.get("/v1/routines", params={"page": page, "pageSize": PAGE_SIZE})
        response.raise_for_status()
        body = response.json()
        routines.extend(body["routines"])
        if page >= body["page_count"]:
            return routines
        page += 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Copy routines with fixed rep targets.")
    parser.add_argument(
        "--copy", nargs=2, action="append", required=True, metavar=("FROM", "TO"),
        help="copy routine FROM into a new routine TO (repeatable)",
    )
    parser.add_argument("--create", action="store_true", help="create the routines in Hevy")
    parser.add_argument("--from-file", type=Path, help="read routines from a saved JSON file")
    args = parser.parse_args()
    if args.create and args.from_file:
        parser.error("--create needs the live API, not --from-file")

    key = os.environ.get("HEVY_API_KEY")
    if not args.from_file and not key:
        print("make_fixed_rep_routines: error: set HEVY_API_KEY first", file=sys.stderr)
        return 2

    http = httpx.Client(base_url=BASE_URL, headers={"api-key": key or ""}, timeout=15.0)
    with http:
        if args.from_file:
            routines = json.loads(args.from_file.read_text())["routines"]
        else:
            routines = fetch_routines(http)
        by_title = {r["title"]: r for r in routines}

        bodies = []
        for source, target in args.copy:
            if source not in by_title:
                names = ", ".join(repr(t) for t in sorted(by_title))
                print(f"error: no routine named {source!r} (found: {names})", file=sys.stderr)
                return 3
            if target in by_title:
                print(f"error: a routine named {target!r} already exists", file=sys.stderr)
                return 3
            bodies.append(to_fixed_rep_routine(by_title[source], target))

        for (source, target), body in zip(args.copy, bodies, strict=True):
            print(f"{source!r} -> {target!r}")
            print("\n".join(describe(by_title[source], body)))
            if not args.create:
                continue
            response = http.post("/v1/routines", json=body)
            if response.is_error:
                print(f"error: HTTP {response.status_code}: {response.text}", file=sys.stderr)
                return 2
            print(f"  created {target!r}")
        if not args.create:
            print("\nDRY RUN: nothing created. Add --create to create these routines.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
