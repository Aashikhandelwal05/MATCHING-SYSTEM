"""In-memory vector store for service embeddings.

Keeps all service embeddings in a single NumPy matrix and a parallel list
of service IDs.  Similarity is the dot product (vectors are L2-normalised,
so this equals cosine similarity).

Thread safety: the store is only mutated inside a single-worker Uvicorn
process, so no explicit locking is needed.
"""
from __future__ import annotations

import numpy as np


class VectorStore:
    def __init__(self) -> None:
        # (N, DIM) matrix – grows as services are added
        self._matrix: np.ndarray = np.empty((0, 384), dtype=np.float32)
        self._service_ids: list[int] = []

    # ------------------------------------------------------------------ #
    # Bulk load at startup
    # ------------------------------------------------------------------ #

    def load(self, service_ids: list[int], vectors: list[np.ndarray]) -> None:
        """Replace the entire store (called once at startup)."""
        if not service_ids:
            self._matrix = np.empty((0, 384), dtype=np.float32)
            self._service_ids = []
            return
        self._service_ids = list(service_ids)
        self._matrix = np.stack(vectors, axis=0).astype(np.float32)

    # ------------------------------------------------------------------ #
    # Live mutations
    # ------------------------------------------------------------------ #

    def add(self, service_id: int, vector: np.ndarray) -> None:
        """Append a single service embedding without restarting."""
        vec = vector.reshape(1, -1).astype(np.float32)
        if self._matrix.shape[0] == 0:
            self._matrix = vec
        else:
            self._matrix = np.vstack([self._matrix, vec])
        self._service_ids.append(service_id)

    def remove(self, service_id: int) -> None:
        """Remove a service's embedding from the store."""
        if service_id not in self._service_ids:
            return
        idx = self._service_ids.index(service_id)
        self._service_ids.pop(idx)
        self._matrix = np.delete(self._matrix, idx, axis=0)

    # ------------------------------------------------------------------ #
    # Similarity search
    # ------------------------------------------------------------------ #

    def similarity(self, query_vec: np.ndarray) -> list[tuple[int, float]]:
        """Return [(service_id, cosine_similarity), ...] for all services.

        Vectors are already L2-normalised so dot product == cosine similarity.
        Results are clipped to [0, 1] and NOT sorted here – sorting is done
        by ranking_service.
        """
        if self._matrix.shape[0] == 0:
            return []
        # (N,) dot product
        scores = (self._matrix @ query_vec.reshape(-1)).clip(0.0, 1.0)
        return list(zip(self._service_ids, scores.tolist()))

    # ------------------------------------------------------------------ #
    # Accessors
    # ------------------------------------------------------------------ #

    @property
    def service_ids(self) -> list[int]:
        return list(self._service_ids)

    def __len__(self) -> int:
        return len(self._service_ids)
