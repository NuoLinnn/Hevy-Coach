import pytest
from pytest_httpx import HTTPXMock


@pytest.fixture(autouse=True)
def _no_real_http(httpx_mock: HTTPXMock) -> HTTPXMock:
    """Every unit test runs with httpx mocked.

    A request that a test did not register with httpx_mock.add_response() never
    reaches the network. It raises httpx.TimeoutException, and the test fails at
    teardown with "The following requests were not expected".
    """
    return httpx_mock
