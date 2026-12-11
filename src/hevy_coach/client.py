"""HTTP client for the Hevy API (SPEC §6). The only module that sees kg."""

import time
from collections.abc import Mapping
from datetime import datetime
from typing import Any, get_args

import httpx

from hevy_coach.models import (
    Routine,
    RoutineExercise,
    Session,
    SetType,
    Workout,
    WorkSet,
)
from hevy_coach.units import kg_to_lb, lb_to_kg

BASE_URL = "https://api.hevyapp.com"
PAGE_SIZE = 10
RETRY_DELAY_S = 2

# Fields the server owns. They are dropped from the PUT body; everything else in
# `raw` is sent back unchanged. (To confirm against the real PUT, SPEC §12.)
READ_ONLY_KEYS = frozenset({"id", "index", "created_at", "updated_at"})
# An exercise in a write body is identified by exercise_template_id only. Hevy sends
# its title in GET responses but rejects it on write: "Unrecognized key(s) in object:
# 'title'" (HTTP 400 from POST /v1/routines, Dec 11).
EXERCISE_READ_ONLY_KEYS = READ_ONLY_KEYS | {"title"}

SET_TYPES: frozenset[str] = frozenset(get_args(SetType))


class HevyAPIError(Exception):
    """Any failure talking to the Hevy API, with a message for the user."""


def _field(data: Mapping[str, Any], key: str) -> Any:
    """data[key], or HevyAPIError if the response doesn't have it."""
    try:
        return data[key]
    except (KeyError, TypeError):
        raise HevyAPIError(f"unexpected response: missing field '{key}'") from None


def _parse_set(data: Mapping[str, Any]) -> WorkSet:
    set_type = _field(data, "type")
    if set_type not in SET_TYPES:
        raise HevyAPIError(f"unexpected response: unknown set type '{set_type}'")
    weight_kg = _field(data, "weight_kg")
    return WorkSet(
        type=set_type,
        weight_lb=None if weight_kg is None else kg_to_lb(weight_kg),
        reps=_field(data, "reps"),
        rpe=data.get("rpe"),  # workouts have it, routines don't
    )


def _parse_time(value: str) -> datetime:
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise HevyAPIError(f"unexpected response: bad time '{value}'") from None


def _parse_routine(data: Mapping[str, Any]) -> Routine:
    exercises = tuple(
        RoutineExercise(
            exercise_title=_field(ex, "title"),
            exercise_template_id=_field(ex, "exercise_template_id"),
            sets=tuple(_parse_set(s) for s in _field(ex, "sets")),
            raw=ex,
        )
        for ex in _field(data, "exercises")
    )
    return Routine(
        id=_field(data, "id"), title=_field(data, "title"), exercises=exercises, raw=data
    )


def _parse_workout(data: Mapping[str, Any]) -> Workout:
    start = _parse_time(_field(data, "start_time"))
    sessions = tuple(
        Session(
            exercise_title=_field(ex, "title"),
            exercise_template_id=_field(ex, "exercise_template_id"),
            start_time=start,
            sets=tuple(_parse_set(s) for s in _field(ex, "sets")),
        )
        for ex in _field(data, "exercises")
    )
    return Workout(
        id=_field(data, "id"), title=_field(data, "title"), start_time=start, sessions=sessions
    )


def _without_read_only(data: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if k not in READ_ONLY_KEYS}


def _set_body(new: WorkSet, raw_sets: list[Mapping[str, Any]], i: int) -> dict[str, Any]:
    """The PUT body for one set. A set we did not change is sent back exactly as Hevy
    gave it, so its kg value never goes through lb and back."""
    if i < len(raw_sets) and _parse_set(raw_sets[i]) == new:
        return _without_read_only(raw_sets[i])
    body = _without_read_only(raw_sets[i]) if i < len(raw_sets) else {}
    body["type"] = new.type
    body["weight_kg"] = None if new.weight_lb is None else lb_to_kg(new.weight_lb)
    body["reps"] = new.reps
    return body


def _routine_body(routine: Routine) -> dict[str, Any]:
    exercises = []
    for ex in routine.exercises:
        raw_sets = list(ex.raw.get("sets", []))
        ex_body = {k: v for k, v in ex.raw.items() if k not in EXERCISE_READ_ONLY_KEYS}
        ex_body["sets"] = [_set_body(s, raw_sets, i) for i, s in enumerate(ex.sets)]
        exercises.append(ex_body)
    body = _without_read_only(routine.raw)
    body["title"] = routine.title
    body["exercises"] = exercises
    return {"routine": body}


class HevyClient:
    def __init__(self, api_key: str, http: httpx.Client | None = None) -> None:
        self._http = http or httpx.Client(timeout=10.0)
        self._headers = {"api-key": api_key}

    def _request(
        self,
        method: str,
        path: str,
        params: Mapping[str, int] | None = None,
        json: Any = None,
    ) -> Any:
        """Send one request, retrying once on 429. Returns the decoded JSON body."""
        for attempt in range(2):
            try:
                response = self._http.request(
                    method, BASE_URL + path, params=params, json=json, headers=self._headers
                )
            except httpx.TimeoutException:
                raise HevyAPIError("the Hevy API timed out") from None
            except httpx.HTTPError as exc:
                raise HevyAPIError(f"network error: {type(exc).__name__}") from None

            if response.status_code == 429 and attempt == 0:
                time.sleep(RETRY_DELAY_S)
                continue
            if response.status_code == 429:
                raise HevyAPIError("rate limited by the Hevy API; try again in a minute")
            if response.status_code in (401, 403):
                raise HevyAPIError(
                    "the Hevy API refused the key: check HEVY_API_KEY and that "
                    "the account has Hevy Pro"
                )
            if response.is_error:
                raise HevyAPIError(f"the Hevy API returned HTTP {response.status_code}")
            if not response.content:
                return None
            try:
                return response.json()
            except ValueError:
                raise HevyAPIError("unexpected response: not JSON") from None
        raise AssertionError("unreachable")

    def _pages(self, resource: str, limit: int | None = None) -> list[Mapping[str, Any]]:
        """Items from /v1/<resource>, page by page, until page_count or limit."""
        items: list[Mapping[str, Any]] = []
        page = 1
        while True:
            body = self._request(
                "GET", f"/v1/{resource}", params={"page": page, "pageSize": PAGE_SIZE}
            )
            items.extend(_field(body, resource))
            if limit is not None and len(items) >= limit:
                return items[:limit]
            if page >= _field(body, "page_count"):
                return items
            page += 1

    def get_routines(self) -> list[Routine]:
        """Every routine on the account, reading all pages."""
        return [_parse_routine(r) for r in self._pages("routines")]

    def get_workouts(self, limit: int) -> list[Workout]:
        """Up to limit workouts, newest first."""
        workouts = [_parse_workout(w) for w in self._pages("workouts", limit)]
        return sorted(workouts, key=lambda w: w.start_time, reverse=True)

    def put_routine(self, routine: Routine) -> None:
        """Replace the routine in Hevy, keeping every field we did not change."""
        self._request("PUT", f"/v1/routines/{routine.id}", json=_routine_body(routine))
