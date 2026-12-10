import os

import pytest
from fastapi.testclient import TestClient

os.environ["TESTING"] = "true"

from app.main import app
from app.repositories.store import store


@pytest.fixture(autouse=True)
def reset_state() -> None:
    """Reset in-memory store before each test."""
    store.reset()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
