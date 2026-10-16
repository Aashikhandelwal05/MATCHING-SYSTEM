"""In-memory category prototypes used to guide similarity filtering."""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from app.models import Service
from app.product_models import Product
from app.services.embedding import EmbeddingBackend

MIN_CATEGORY_SIMILARITY = 0.25
SECOND_CATEGORY_MIN_SIMILARITY = 0.30
SECOND_CATEGORY_MAX_GAP = 0.10


class CategoryIndex:
    """Category/type keyed normalized vectors built once at application startup."""

    def __init__(self, prototypes: dict[tuple[str, str], np.ndarray] | None = None) -> None:
        self.prototypes = {
            key: self._normalize(vector)
            for key, vector in (prototypes or {}).items()
        }

    @staticmethod
    def _normalize(vector: np.ndarray) -> np.ndarray:
        vector = np.asarray(vector, dtype=np.float32).reshape(-1)
        norm = np.linalg.norm(vector)
        return vector / norm if norm else vector

    @classmethod
    def build(
        cls, items: list[Service], backend: EmbeddingBackend,
        products: list[Product] | None = None,
    ) -> "CategoryIndex":
        names: dict[tuple[str, str], list[str]] = defaultdict(list)
        for item in items:
            # Product rows are no longer stored in the services table; legacy
            # product rows are ignored here and removed during the data reset.
            if item.item_type == "service":
                names[("service", item.category)].append(item.name)
        for product in products or []:
            names[("product", product.category)].append(product.name)
        keys = list(names)
        if not keys:
            return cls()
        texts = [
            f"{category}. Items in this category include: " + "; ".join(names[key])
            for key in keys
            for item_type, category in [key]
        ]
        vectors = backend.embed(texts)
        return cls(dict(zip(keys, vectors)))

    def top_categories(
        self, query_vector: np.ndarray, item_type: str = "any", limit: int = 2,
    ) -> list[tuple[tuple[str, str], float]]:
        query_vector = self._normalize(query_vector)
        candidates = []
        for key, prototype in self.prototypes.items():
            if item_type in ("service", "product") and key[0] != item_type:
                continue
            similarity = float(np.dot(query_vector, prototype))
            candidates.append((key, similarity))
        return sorted(candidates, key=lambda pair: pair[1], reverse=True)[:limit]

    def query_categories(
        self, query_vector: np.ndarray, item_type: str = "any",
    ) -> tuple[set[tuple[str, str]], bool, tuple[str, str] | None, float]:
        """Return confident query categories and whether the request is vague.

        The strongest category is used once it clears the vague-query floor.
        A second category is included only when it is independently plausible
        and close to the strongest category, avoiding weak semantic drift.
        """
        matches = self.top_categories(query_vector, item_type=item_type, limit=2)
        if not matches or matches[0][1] < MIN_CATEGORY_SIMILARITY:
            if matches:
                return set(), True, matches[0][0], matches[0][1]
            return set(), True, None, 0.0
        selected = {matches[0][0]}
        if len(matches) > 1:
            second_score = matches[1][1]
            if (
                second_score >= SECOND_CATEGORY_MIN_SIMILARITY
                and matches[0][1] - second_score <= SECOND_CATEGORY_MAX_GAP
            ):
                selected.add(matches[1][0])
        return selected, False, matches[0][0], matches[0][1]
