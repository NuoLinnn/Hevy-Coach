"""Record real Hevy API responses to compare against the synthetic fixtures.

    HEVY_API_KEY=... uv run python scripts/record_fixtures.py [--pages 2]

Writes tests/fixtures/api/recorded/{routines,workouts}_page<N>.json. Sends GET
requests only. Ids are replaced with stable fake ones, and free-text notes and
descriptions are blanked. Exercise template ids are kept, because they are Hevy's
public exercise ids.
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import httpx

BASE_URL = "https://api.hevyapp.com"
OUT = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "api" / "recorded"
ID_KEYS = {"id", "routine_id", "folder_id"}
TEXT_KEYS = {"notes", "description"}


class Sanitizer:
    def __init__(self) -> None:
        self._ids: dict[str, str] = {}

    def fake_id(self, real: str) -> str:
        return self._ids.setdefault(real, f"id-{len(self._ids) + 1}")

    def clean(self, value: Any) -> Any:
        if isinstance(value, dict):
            out: dict[str, Any] = {}
            for key, v in value.items():
                if key in ID_KEYS and v is not None:
                    out[key] = self.fake_id(str(v))
                elif key in TEXT_KEYS and isinstance(v, str):
                    out[key] = ""
                else:
                    out[key] = self.clean(v)
            return out
        if isinstance(value, list):
            return [self.clean(v) for v in value]
        return value


def main() -> int:
    parser = argparse.ArgumentParser(description="Record real Hevy API responses.")
    parser.add_argument("--pages", type=int, default=2, help="pages of each (default 2)")
    args = parser.parse_args()

    key = os.environ.get("HEVY_API_KEY")
    if not key:
        print("record_fixtures: error: set HEVY_API_KEY first", file=sys.stderr)
        return 2

    OUT.mkdir(parents=True, exist_ok=True)
    sanitizer = Sanitizer()  # shared, so a routine_id in a workout matches its routine
    with httpx.Client(base_url=BASE_URL, headers={"api-key": key}, timeout=15.0) as http:
        for resource in ("routines", "workouts"):
            for page in range(1, args.pages + 1):
                response = http.get(f"/v1/{resource}", params={"page": page, "pageSize": 10})
                if response.status_code != 200:
                    print(f"{resource} page {page}: HTTP {response.status_code}", file=sys.stderr)
                    return 2
                body = response.json()
                path = OUT / f"{resource}_page{page}.json"
                path.write_text(json.dumps(sanitizer.clean(body), indent=2) + "\n")
                print(f"wrote {path.relative_to(OUT.parents[3])}")
                if page >= body.get("page_count", 0):
                    break
    return 0


if __name__ == "__main__":
    sys.exit(main())
