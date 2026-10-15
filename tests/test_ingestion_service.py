"""Tests for ingestion_service.py."""
from __future__ import annotations

import pytest
from sqlmodel import Session, SQLModel, create_engine, StaticPool, select

from app.models import Service, Embedding
from app.config import Settings
from app.schemas import ServiceCreate
from app.services.embedding import DummyBackend
from app.services.ingestion_service import (
    _service_text,
    ingest_service,
    refresh_service_embedding,
)
from app.services.vector_store import VectorStore


@pytest.fixture
def fresh_env():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    backend = DummyBackend()
    store = VectorStore()
    with Session(engine) as session:
        yield session, store, backend


def make_body(**kwargs) -> ServiceCreate:
    defaults = dict(
        code="SVC-T01", name="Test Service", category="Plumbing",
        description="A test service", provider_name="Provider A",
        city="Jaipur", remote_available=False,
        price_type="hourly", price=400.0,
        min_duration_hours=1.0, max_duration_hours=5.0,
        available=True, available_days="Mon-Fri", rating=4.0,
    )
    defaults.update(kwargs)
    return ServiceCreate(**defaults)


def test_ingest_creates_service_and_embedding(fresh_env):
    session, store, backend = fresh_env
    body = make_body()
    svc = ingest_service(body, session, store, backend)
    assert svc.id is not None
    assert svc.code == "SVC-T01"
    # Embedding should be in DB
    emb = session.exec(select(Embedding).where(Embedding.service_id == svc.id)).first()
    assert emb is not None
    assert len(emb.vector) > 0
    assert emb.model_version == backend.model_version


def test_ingest_adds_to_vector_store(fresh_env):
    session, store, backend = fresh_env
    body = make_body()
    svc = ingest_service(body, session, store, backend)
    assert svc.id in store.service_ids


def test_empty_description_allowed(fresh_env):
    session, store, backend = fresh_env
    body = make_body(description="")
    svc = ingest_service(body, session, store, backend)
    assert svc.description == ""


def test_duplicate_ingest_raises_db_error(fresh_env):
    """Duplicate detection is at the router level; ingest_service itself will
    raise a DB unique constraint error – that's the expected behavior."""
    session, store, backend = fresh_env
    body = make_body(code="SVC-DUP")
    ingest_service(body, session, store, backend)
    with pytest.raises(Exception):
        ingest_service(body, session, store, backend)


def test_service_text_puts_category_first():
    text = _service_text("Deep Home Cleaning", "Home Cleaning", "Kitchen and bathroom sanitization.")
    assert text.startswith("Home Cleaning service:")
    assert "Deep Home Cleaning" in text
    assert "Kitchen and bathroom sanitization." in text


def test_refresh_service_embedding_updates_stored_vector(fresh_env):
    session, store, backend = fresh_env
    svc = ingest_service(make_body(), session, store, backend)
    original = session.exec(select(Embedding).where(Embedding.service_id == svc.id)).first()
    assert original is not None
    old_vector = bytes(original.vector)

    svc.name = "Updated Leak Repair"
    session.add(svc)
    session.commit()
    refresh_service_embedding(svc, session, store, backend)

    updated = session.exec(select(Embedding).where(Embedding.service_id == svc.id)).first()
    assert updated is not None
    assert bytes(updated.vector) != old_vector
    assert svc.id in store.service_ids


def test_invalid_price_type_raises():
    with pytest.raises(Exception):
        ServiceCreate(
            code="SVC-BAD", name="Bad", category="X",
            provider_name="P", city="Delhi",
            price_type="weekly",  # invalid
            price=100.0, min_duration_hours=1.0, max_duration_hours=5.0,
        )


def test_embedding_model_can_be_configured_by_environment(monkeypatch):
    monkeypatch.setenv("API_KEY", "test-key")
    monkeypatch.setenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
    settings = Settings(_env_file=None)
    assert settings.embedding_model == "BAAI/bge-small-en-v1.5"
