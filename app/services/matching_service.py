"""Similarity search: embed the request and score eligible services."""
from __future__ import annotations

import numpy as np

from app.services.embedding import EmbeddingBackend
from app.services.filter_service import FilterResult
from app.services.vector_store import VectorStore


def build_request_text(service_needed: str, notes: str | None) -> str:
    """Compose the text used to embed a customer request."""
    parts = [service_needed]
    if notes:
        parts.append(notes)
    return ". ".join(parts)


def compute_similarities(
    eligible: list[FilterResult],
    store: VectorStore,
    backend: EmbeddingBackend,
    service_needed: str,
    notes: str | None,
    min_similarity: float,
) -> tuple[np.ndarray, list[FilterResult], list[float]]:
    """Embed the request and return per-eligible-service similarities.

    Returns:
        query_vec   – the embedded request vector
        kept        – eligible FilterResults whose similarity >= min_similarity
        similarities – matching float scores for each item in kept
    """
    request_text = build_request_text(service_needed, notes)
    query_vec = backend.embed([request_text])[0]  # shape (DIM,)

    # Get (service_id, similarity) for ALL services in the store
    all_sims: dict[int, float] = {sid: sim for sid, sim in store.similarity(query_vec)}

    kept: list[FilterResult] = []
    similarities: list[float] = []

    for fr in eligible:
        sim = all_sims.get(fr.service.id, 0.0)
        if sim >= min_similarity:
            kept.append(fr)
            similarities.append(sim)

    return query_vec, kept, similarities
