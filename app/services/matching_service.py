"""Similarity search: embed the request and score eligible services."""
from __future__ import annotations

import numpy as np

from app.services.embedding import EmbeddingBackend
from app.services.filter_service import FilterResult
from app.services.vector_store import VectorStore
from app.services.category_service import CategoryIndex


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
    category_index: CategoryIndex | None = None,
    item_type: str = "any",
    outside_category_min_similarity: float = 0.55,
    in_category_min_similarity: float = 0.30,
) -> tuple[np.ndarray, list[FilterResult], list[float], set[tuple[str, str]], tuple[str, str] | None, float]:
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

    query_categories: set[tuple[str, str]] = set()
    vague = True
    top_category: tuple[str, str] | None = None
    top_category_similarity = 0.0
    if category_index is not None:
        query_categories, vague, top_category, top_category_similarity = category_index.query_categories(
            query_vec, item_type=item_type,
        )

    kept: list[FilterResult] = []
    similarities: list[float] = []

    for fr in eligible:
        sim = all_sims.get(fr.service.id, 0.0)
        item_category = (fr.service.item_type, fr.service.category)
        is_query_category = item_category in query_categories
        if vague:
            threshold = min_similarity
        elif item_category == top_category and top_category_similarity >= 0.45:
            threshold = in_category_min_similarity
        elif is_query_category:
            threshold = min_similarity
        else:
            threshold = outside_category_min_similarity
        if sim >= threshold:
            kept.append(fr)
            similarities.append(sim)

    return query_vec, kept, similarities, query_categories, top_category, top_category_similarity
