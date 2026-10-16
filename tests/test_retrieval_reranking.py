from __future__ import annotations

import numpy as np
import sys
from types import SimpleNamespace

from app.models import Override
from app.services.category_service import CategoryIndex
from app.services import retrieval_reranking
from app.services.retrieval_reranking import compose_score, service_constraint_score, sigmoid
from tests.conftest import API_HEADERS
from tests.test_api_match import SERVICE_BODY


def test_soft_constraints_return_ten_and_exact_matches_precede_relaxed(client):
    query = "plumber pipe leak repair"
    backend = client.app.state.embedding_backend
    client.app.state.category_index = CategoryIndex({("service", "Plumbing"): backend.embed([query])[0]})
    for i in range(15):
        body = {
            **SERVICE_BODY,
            "code": f"SOFT-{i:02d}",
            "name": f"Plumbing pipe leak option {i}",
            "category": "Plumbing",
            "city": "Jaipur" if i < 5 else "Mumbai",
            "price": 300 if i < 5 else 900,
            "available": i != 14,
        }
        assert client.post("/api/v1/records", json=body, headers=API_HEADERS).status_code == 201
    response = client.post("/api/v1/match", json={
        "service_needed": query, "item_type": "service", "city": "Jaipur",
        "duration_hours": 2, "budget": 1000,
    }, headers=API_HEADERS)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["returned"] == 10
    tiers = [result["match_tier"] for result in payload["results"]]
    assert "exact" in tiers and "relaxed" in tiers
    assert max(i for i, tier in enumerate(tiers) if tier == "exact") < min(i for i, tier in enumerate(tiers) if tier == "relaxed")


def test_hidden_services_never_return_even_when_needed_to_fill_top_ten(client):
    query = "plumber water leak"
    backend = client.app.state.embedding_backend
    client.app.state.category_index = CategoryIndex({("service", "Plumbing"): backend.embed([query])[0]})
    created_ids = []
    for i in range(12):
        response = client.post("/api/v1/records", json={
            **SERVICE_BODY, "code": f"HIDE-{i:02d}", "name": f"Plumbing leak {i}",
            "category": "Plumbing",
        }, headers=API_HEADERS)
        created_ids.append(response.json()["id"])
    session_gen = client.app.dependency_overrides[__import__("app.database", fromlist=["get_session"]).get_session]()
    session = next(session_gen)
    session.add(Override(service_id=created_ids[0], action="hide"))
    session.commit()
    next(session_gen, None)
    response = client.post("/api/v1/match", json={
        "service_needed": query, "item_type": "service", "city": "Jaipur", "budget": 3000,
    }, headers=API_HEADERS)
    assert response.status_code == 200
    assert response.json()["returned"] == 10
    assert created_ids[0] not in {row["service_id"] for row in response.json()["results"]}


def test_product_spec_exact_match_is_ranked_above_partial_match(client):
    from app.product_models import Product

    query = "laptop with 16GB RAM and 512GB SSD"
    backend = client.app.state.embedding_backend
    session_gen = client.app.dependency_overrides[__import__("app.database", fromlist=["get_session"]).get_session]()
    session = next(session_gen)
    exact = Product(code="SPEC-EXACT", name="Laptop standard edition", brand="A", category="laptop",
                    price=50000, description="Laptop computer", specs={"ram_gb": 16, "storage_gb": 512, "storage_type": "SSD"})
    partial = Product(code="SPEC-PARTIAL", name="Laptop high memory edition", brand="B", category="laptop",
                      price=50000, description="Laptop computer with memory", specs={"ram_gb": 16, "storage_gb": 256, "storage_type": "SSD"})
    session.add_all([exact, partial]); session.commit(); session.refresh(exact); session.refresh(partial)
    for product in (exact, partial):
        client.app.state.vector_store.add(product.id, backend.embed([query])[0], "product")
    next(session_gen, None)
    response = client.post("/api/v1/match", json={"service_needed": query, "item_type": "product"}, headers=API_HEADERS)
    assert response.status_code == 200, response.text
    rows = response.json()["results"]
    assert rows[0]["code"] == "SPEC-EXACT"
    assert rows[0]["matched_features"] == ["ram_gb", "storage_gb", "storage_type"]
    assert rows[1]["missing_features"] == ["storage_gb"]


def test_reranking_math_is_bounded_and_deterministic():
    assert np.allclose(sigmoid(np.asarray([-100, 0, 100])), [0.0, 0.5, 1.0])
    assert compose_score(1.0, 1.0, 1.0) == 100.0
    assert compose_score(0.0, 0.0, 0.0) == 0.0
    assert service_constraint_score(type("S", (), {"city":"Jaipur", "price_type":"fixed", "price":100,
        "min_duration_hours":1, "max_duration_hours":2, "available":True})(), "Mumbai", 100, 4)[1] == "relaxed"


def test_cross_encoder_is_resolved_from_local_cache_only(monkeypatch):
    snapshot_calls = []
    cross_encoder_calls = []

    def snapshot_download(model_name, *, local_files_only):
        snapshot_calls.append((model_name, local_files_only))
        return "C:/cached/cross-encoder"

    class FakeCrossEncoder:
        def __init__(self, model_path, **kwargs):
            cross_encoder_calls.append((model_path, kwargs))

    monkeypatch.setenv("CROSS_ENCODER_ENABLED", "true")
    monkeypatch.setenv("CROSS_ENCODER_MODEL", "test/cross-encoder")
    monkeypatch.setitem(sys.modules, "huggingface_hub", SimpleNamespace(snapshot_download=snapshot_download))
    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(CrossEncoder=FakeCrossEncoder))
    monkeypatch.setattr(retrieval_reranking, "_cross_encoder", None)
    monkeypatch.setattr(retrieval_reranking, "_cross_encoder_checked", False)

    assert retrieval_reranking._get_cross_encoder() is not None
    assert snapshot_calls == [("test/cross-encoder", True)]
    assert cross_encoder_calls[0][0] == "C:/cached/cross-encoder"
