from __future__ import annotations

import logging

from sqlmodel import Session, SQLModel, create_engine, select
from sqlalchemy.pool import StaticPool

from app.models import Embedding, Service
from app.services.embedding import DummyBackend
from app.services.embedding_check import load_versioned_embeddings
from app.services.category_service import CategoryIndex
from app.services.vector_store import VectorStore


def test_mismatched_embedding_version_reembeds_all_items(caplog):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    backend = DummyBackend()
    store = VectorStore()
    with Session(engine) as session:
        service = Service(
            code="SVC-VERSION", name="Leak repair", category="Plumbing", description="Water pipe repair",
            provider_name="Provider", city="Jaipur", remote_available=False, item_type="service",
            price_type="hourly", price=400, min_duration_hours=1, max_duration_hours=4,
            available=True, available_days="Mon-Fri", rating=4,
        )
        session.add(service)
        session.commit()
        session.refresh(service)
        session.add(Embedding(
            record_id=service.id, record_type="service", service_id=service.id,
            vector=bytes(384 * 4), model_version="old-embedding-model",
        ))
        session.commit()

        with caplog.at_level(logging.WARNING):
            load_versioned_embeddings([service], session, store, backend, "all-MiniLM-L6-v2")

        stored = session.exec(select(Embedding).where(Embedding.service_id == service.id)).one()
        assert stored.model_version == backend.model_version
        assert len(store) == 1
        assert len(CategoryIndex.build([service], backend).prototypes) == 1
        assert "re-embedding all 1 items" in caplog.text
