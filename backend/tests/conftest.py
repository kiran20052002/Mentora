import os

import pytest
from fastapi.testclient import TestClient

os.environ["TESTING"] = "true"

from app.core.rate_limit import auth_rate_limiter
from app.main import app
from app.repositories.store import store


@pytest.fixture(autouse=True)
def reset_state() -> None:
    """Reset in-memory store and rate limiter before each test."""
    store.reset()
    auth_rate_limiter.reset()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
