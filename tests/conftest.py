import pytest
from fastapi.testclient import TestClient

from shortener.app import create_app
from shortener.config import Settings

ALICE = {"X-API-Key": "alice-test-key-000000"}
BOB = {"X-API-Key": "bob-test-key-00000000"}


class Clock:
    now = 1_800_000_000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def settings(tmp_path):
    return Settings(
        api_keys={"alice": ALICE["X-API-Key"], "bob": BOB["X-API-Key"]},
        database_path=str(tmp_path / "test.db"),
        rate_limit_requests=1000,
    )


@pytest.fixture
def client(settings, clock):
    return TestClient(create_app(settings, clock), follow_redirects=False)
