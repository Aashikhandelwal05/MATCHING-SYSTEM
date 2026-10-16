"""Typed in-memory embedding index for services and products."""
from __future__ import annotations

import numpy as np


class VectorStore:
    def __init__(self) -> None:
        self._matrices = {
            "service": np.empty((0, 384), dtype=np.float32),
            "product": np.empty((0, 384), dtype=np.float32),
        }
        self._ids: dict[str, list[int]] = {"service": [], "product": []}

    def load(
        self, service_ids: list[int], vectors: list[np.ndarray],
        product_ids: list[int] | None = None, product_vectors: list[np.ndarray] | None = None,
    ) -> None:
        """Replace both indexes. Existing service-only callers remain supported."""
        for kind, ids, values in (
            ("service", service_ids, vectors),
            ("product", product_ids or [], product_vectors or []),
        ):
            self._ids[kind] = list(ids)
            self._matrices[kind] = (
                np.stack(list(values), axis=0).astype(np.float32)
                if len(values) else np.empty((0, 384), dtype=np.float32)
            )

    def add(self, record_id: int, vector: np.ndarray, item_type: str = "service") -> None:
        vec = vector.reshape(1, -1).astype(np.float32)
        matrix = self._matrices[item_type]
        self._matrices[item_type] = vec if not matrix.shape[0] else np.vstack([matrix, vec])
        self._ids[item_type].append(record_id)

    def load_product_index(self, product_ids: list[int], vectors: list[np.ndarray]) -> None:
        self._ids["product"] = list(product_ids)
        self._matrices["product"] = (
            np.stack(list(vectors), axis=0).astype(np.float32)
            if len(vectors) else np.empty((0, 384), dtype=np.float32)
        )

    def remove(self, record_id: int, item_type: str = "service") -> None:
        ids = self._ids[item_type]
        if record_id in ids:
            index = ids.index(record_id)
            ids.pop(index)
            self._matrices[item_type] = np.delete(self._matrices[item_type], index, axis=0)

    def similarity(self, query_vec: np.ndarray, item_type: str = "service") -> list[tuple[int, float]]:
        """Return similarities for only the requested type, or both for `any`."""
        kinds = ("service", "product") if item_type == "any" else (item_type,)
        output: list[tuple[int, float]] = []
        for kind in kinds:
            matrix = self._matrices[kind]
            if matrix.shape[0]:
                scores = (matrix @ query_vec.reshape(-1)).clip(0.0, 1.0)
                output.extend(zip(self._ids[kind], scores.tolist()))
        return output

    @property
    def service_ids(self) -> list[int]:
        return list(self._ids["service"])

    @property
    def product_ids(self) -> list[int]:
        return list(self._ids["product"])

    def __len__(self) -> int:
        return len(self._ids["service"]) + len(self._ids["product"])
