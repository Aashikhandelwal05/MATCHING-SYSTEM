"""pytest configuration: fixtures for test DB, dummy backend, and test client."""
from __future__ import annotations

import os

# Force dummy backend and test settings BEFORE any app imports
os.environ["EMBEDDING_BACKEND"] = "dummy"
os.environ["CROSS_ENCODER_ENABLED"] = "false"
os.environ["API_KEY"] = "test-key-123"
os.environ["DATABASE_URL"] = "sqlite://"   # in-memory, overridden per-fixture
os.environ["MIN_SIMILARITY"] = "0.0"       # allow all similarities in tests
os.environ["OUTSIDE_CATEGORY_MIN_SIMILARITY"] = "0.55"
os.environ["IN_CATEGORY_MIN_SIMILARITY"] = "0.0"
os.environ["W_SIMILARITY"] = "0.60"
os.environ["W_PRICE"] = "0.15"
os.environ["W_LOCATION"] = "0.10"
os.environ["W_RATING"] = "0.10"
os.environ["W_DURATION"] = "0.05"

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, StaticPool

from app.services.embedding import DummyBackend
from app.services.vector_store import VectorStore

# ── Shared API key header ────────────────────────────────────────────────────
API_HEADERS = {"X-API-Key": "test-key-123"}


# ── Full FastAPI test client with isolated in-memory DB ──────────────────────

@pytest.fixture(name="client")
def client_fixture():
    """Returns a TestClient backed by an isolated in-memory SQLite DB and
    dummy embedding backend. Tables are created fresh for each test function."""
    from app.main import create_app
    from app.database import get_session

    # Create a fresh in-memory engine for this test
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    # Create all tables on this engine
    SQLModel.metadata.create_all(test_engine)

    test_app = create_app()

    # Override the DB session dependency to use test engine
    def override_session():
        with Session(test_engine) as s:
            yield s

    test_app.dependency_overrides[get_session] = override_session

    # Pre-wire app.state so the lifespan is not needed
    backend = DummyBackend()
    store = VectorStore()

    # Use raise_server_exceptions=False so 5xx are returned as responses
    with TestClient(test_app, raise_server_exceptions=False) as c:
        # Manually set state (bypasses lifespan that would try to use real DB/model)
        c.app.state.embedding_backend = backend
        c.app.state.vector_store = store
        yield c
