import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

API_FIXTURES = Path(__file__).parent / "fixtures" / "api"


def load_api_fixture(name: str) -> dict[str, Any]:
    """Load tests/fixtures/api/<name>.json."""
    return json.loads((API_FIXTURES / f"{name}.json").read_text())


@pytest.fixture
def api_fixture() -> Callable[[str], dict[str, Any]]:
    return load_api_fixture
