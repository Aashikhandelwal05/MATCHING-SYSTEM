from __future__ import annotations

import numpy as np

from app.models import Service
from app.services.category_service import CategoryIndex
from app.services.filter_service import FilterResult
from app.services.matching_service import compute_similarities
from app.services.vector_store import VectorStore


class VectorBackend:
    model_version = "test-vectors"

    def embed(self, texts: list[str]) -> np.ndarray:
        result = []
        for text in texts:
            if text == "query" or text == "item-in" or text == "item-out":
                result.append([1.0, 0.0, 0.0])
            elif text == "vague":
                result.append([0.4, 0.0, 0.9165151])
            else:
                result.append([0.4, 0.9165151, 0.0])
        return np.asarray(result, dtype=np.float32)


def _item(item_id: int, category: str, item_type: str = "service") -> FilterResult:
    return FilterResult(
        service=Service(
            id=item_id, code=f"T-{item_id}", name=f"item-{category.lower()}",
            category=category, description="", provider_name="Provider", city="Jaipur",
            remote_available=False, item_type=item_type, stock=1 if item_type == "product" else None,
            price_type="fixed", price=100, min_duration_hours=1 if item_type == "service" else None,
            max_duration_hours=2 if item_type == "service" else None, available=True, rating=4,
        ),
        eligible=True,
        total_cost=100,
    )


def _match(item: FilterResult, prototype: np.ndarray, query: str = "query", item_type: str = "any"):
    backend = VectorBackend()
    store = VectorStore()
    store.add(item.service.id, backend.embed(["item-in"])[0] if item.service.category == "In" else backend.embed(["item-out"])[0])
    index = CategoryIndex({("service", "In"): prototype})
    return compute_similarities(
        [item], store, backend, query, None, 0.30, index, item_type, 0.55,
    )


def test_query_category_items_keep_base_threshold_and_get_category_reason_context():
    item = _item(1, "In")
    _, kept, sims, query_categories, _, _ = _match(item, np.array([1, 0, 0], dtype=np.float32))
    assert kept == [item]
    assert sims == [1.0]
    assert ("service", "In") in query_categories


def test_outside_category_items_use_higher_threshold():
    item = _item(2, "Out")
    backend = VectorBackend()
    store = VectorStore()
    store.add(2, np.array([0.4, 0.9165151, 0], dtype=np.float32))
    index = CategoryIndex({("service", "In"): np.array([1, 0, 0], dtype=np.float32)})
    _, kept, _, cats, _, _ = compute_similarities([item], store, backend, "query", None, 0.30, index, "any", 0.55)
    assert ("service", "In") in cats
    assert kept == []


def test_vague_query_falls_back_to_base_threshold():
    item = _item(3, "Out")
    backend = VectorBackend()
    store = VectorStore()
    store.add(3, np.array([0.4, 0.9165151, 0], dtype=np.float32))
    index = CategoryIndex({("service", "In"): np.array([0, 1, 0], dtype=np.float32)})
    store.remove(3)
    store.add(3, np.array([1.0, 0.0, 0.0], dtype=np.float32))
    _, kept, _, cats, _, _ = compute_similarities([item], store, backend, "vague", None, 0.30, index, "any", 0.55)
    assert kept == [item]
    assert cats == set()


def test_item_type_restricts_category_candidates():
    index = CategoryIndex({
        ("service", "Service Category"): np.array([1, 0, 0], dtype=np.float32),
        ("product", "Product Category"): np.array([1, 0, 0], dtype=np.float32),
    })
    matches = index.top_categories(np.array([1, 0, 0], dtype=np.float32), item_type="product")
    assert [key for key, _ in matches] == [("product", "Product Category")]


def test_weak_second_category_is_excluded():
    index = CategoryIndex({
        ("product", "Laptops"): np.array([0.536, 0.844, 0], dtype=np.float32),
        ("service", "Home Tutoring"): np.array([0.266, 0.964, 0], dtype=np.float32),
    })
    query = np.array([1, 0, 0], dtype=np.float32)
    categories, vague, _, _ = index.query_categories(query)
    assert not vague
    assert categories == {("product", "Laptops")}


def test_lower_minimum_applies_to_high_confidence_top_category_only():
    backend = VectorBackend()
    top_item = _item(10, "In")
    outside_item = _item(11, "Out")
    index = CategoryIndex({("service", "In"): np.array([1, 0, 0], dtype=np.float32)})
    store = VectorStore()
    low_sim = np.array([0.20, 0.9797959, 0], dtype=np.float32)
    store.add(10, low_sim)
    store.add(11, low_sim)
    _, kept, _, cats, top_category, confidence = compute_similarities(
        [top_item, outside_item], store, backend, "query", None,
        0.30, index, "any", 0.55, 0.15,
    )
    assert cats == {("service", "In")}
    assert top_category == ("service", "In")
    assert confidence >= 0.45
    assert kept == [top_item]
