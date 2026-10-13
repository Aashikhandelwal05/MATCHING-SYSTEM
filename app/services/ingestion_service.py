"""Ingest (validate, embed, save) a single service into the DB and vector store."""
from __future__ import annotations

import numpy as np
from sqlmodel import Session, select

from app.models import Embedding, Service
from app.schemas import ServiceCreate
from app.services.embedding import EmbeddingBackend
from app.services.vector_store import VectorStore


def _service_text(name: str, category: str, description: str) -> str:
    """Text used for embedding a service.

    The category is placed first so listings in the same domain cluster
    together even when names share generic words like "home" or "service".
    """
    desc = (description or "").strip()
    if desc:
        return f"{category} service: {name}. {desc}"
    return f"{category} service: {name}."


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


def refresh_service_embedding(
    svc: Service,
    session: Session,
    store: VectorStore,
    backend: EmbeddingBackend,
) -> None:
    """Recompute and persist the embedding for an existing service."""
    text = _service_text(svc.name, svc.category, svc.description)
    vec: np.ndarray = backend.embed([text])[0]
    blob = vec.astype(np.float32).tobytes()

    emb = session.exec(select(Embedding).where(Embedding.service_id == svc.id)).first()
    if emb is None:
        session.add(
            Embedding(
                record_id=svc.id,
                record_type="service",
                vector=blob,
                model_version=backend.model_version,
                service_id=svc.id,
            )
        )
    else:
        emb.vector = blob
        emb.model_version = backend.model_version

    session.commit()
    store.remove(svc.id)
    store.add(svc.id, vec)
