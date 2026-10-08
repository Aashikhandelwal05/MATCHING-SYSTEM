"""Ingest (validate, embed, save) a single service into the DB and vector store."""
from __future__ import annotations

import numpy as np
from sqlmodel import Session

from app.models import Embedding, Service
from app.schemas import ServiceCreate
from app.services.embedding import EmbeddingBackend
from app.services.vector_store import VectorStore


def _service_text(name: str, category: str, description: str) -> str:
    """Text used for embedding a service."""
    return f"{name}. {category}. {description}"


def ingest_service(
    body: ServiceCreate,
    session: Session,
    store: VectorStore,
    backend: EmbeddingBackend,
) -> Service:
    """Create service, compute its embedding, persist both, update the store."""
    svc = Service(**body.model_dump())
    session.add(svc)
    session.flush()  # assigns svc.id without committing

    # Embed
    text = _service_text(svc.name, svc.category, svc.description)
    vec: np.ndarray = backend.embed([text])[0]

    # Persist embedding as raw float32 bytes (portable across SQLite & Postgres)
    emb = Embedding(
        record_id=svc.id,
        record_type="service",
        vector=vec.astype(np.float32).tobytes(),
        model_version=backend.model_version,
        service_id=svc.id,
    )
    session.add(emb)
    session.commit()
    session.refresh(svc)

    # Update in-memory store
    store.add(svc.id, vec)
    return svc
