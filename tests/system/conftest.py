"""System tests talk to the real Hevy API with my key.

They run only with `uv run pytest -m system`, and are skipped if HEVY_API_KEY is not
set. They only ever send GET requests. Nothing here changes my account.
"""

import os
from collections.abc import Iterator

import httpx
import pytest

from hevy_coach.client import BASE_URL


@pytest.fixture(scope="session")
def api_key() -> str:
    key = os.environ.get("HEVY_API_KEY")
    if not key:
        pytest.skip("HEVY_API_KEY is not set")
    return key


@pytest.fixture(scope="session")
def live(api_key: str) -> Iterator[httpx.Client]:
    with httpx.Client(
        base_url=BASE_URL, headers={"api-key": api_key}, timeout=15.0
    ) as client:
        yield client
