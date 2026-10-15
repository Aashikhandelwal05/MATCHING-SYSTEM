"""Verify stored embedding versions and refresh the store when they are stale."""
from __future__ import annotations

import logging

import numpy as np
from sqlmodel import Session, select

from app.models import Embedding, Service
from app.services.embedding import EmbeddingBackend
from app.services.ingestion_service import refresh_service_embedding
from app.services.vector_store import VectorStore

logger = logging.getLogger(__name__)


def load_versioned_embeddings(
    services: list[Service],
    session: Session,
    store: VectorStore,
    backend: EmbeddingBackend,
    configured_model: str,
) -> None:
    """Load stored vectors if current; otherwise regenerate every service vector.

    The configured model is the expected version for sentence-transformers.
    For a non-model backend (e.g. the test dummy backend), its own version is
    authoritative.
    """
    expected_version = backend.model_version
    stored = session.exec(select(Embedding)).all()
    by_service = {embedding.service_id: embedding for embedding in stored if embedding.service_id is not None}
    stale = any(embedding.model_version != expected_version for embedding in stored) or len(by_service) != len(services) or any(
        by_service.get(service.id) is None
        or by_service[service.id].model_version != expected_version
        for service in services
    )

    if stale:
        logger.warning(
            "Stored embedding model versions do not match configured EMBEDDING_MODEL=%s "
            "(active backend version=%s); re-embedding all %d items.",
            configured_model,
            expected_version,
            len(services),
        )
        try:
            for service in services:
                refresh_service_embedding(service, session, store, backend)
        except Exception as exc:
            raise RuntimeError(
                f"Could not re-embed all items with EMBEDDING_MODEL={configured_model}; "
                "refusing to start with mismatched embeddings."
            ) from exc
        return

    service_ids: list[int] = []
    vectors: list[np.ndarray] = []
    for service in services:
        embedding = by_service[service.id]
        service_ids.append(service.id)
        vectors.append(np.frombuffer(embedding.vector, dtype=np.float32).copy())
    store.load(service_ids, vectors)
