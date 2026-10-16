from __future__ import annotations

import pytest
import numpy as np

from app.product_models import Product
from app.services.embedding import DummyBackend
from app.services.product_matching import (
    ProductWeights,
    detect_product_category,
    feature_is_met,
    match_products,
)
from app.services.spec_service import parse_specs


def _product(code: str, name: str, category: str, price: float, specs: dict) -> Product:
    return Product(code=code, name=name, brand="TestBrand", category=category,
                   price=price, specs=specs, description="Test catalog item.")


def test_existing_parser_extracts_required_feature_patterns_and_empty_text():
    parsed, _ = parse_specs("laptop with 32GB RAM and 1TB SSD")
    assert parsed["ram_gb"] == 32
    assert parsed["storage_gb"] == 1024
    assert parsed["storage_type"] == "ssd"
    phone, _ = parse_specs("phone with 8GB RAM, 5G and 50MP camera")
    assert phone == {"ram_gb": 8, "five_g": True, "camera_mp": 50}
    assert parse_specs("find a laptop")[0] == {}


@pytest.mark.parametrize(
    ("key", "wanted", "actual", "expected"),
    [
        ("ram_gb", 16, 32, True),
        ("ram_gb", 32, 16, False),
        ("five_g", True, True, True),
        ("five_g", True, False, False),
        ("storage_type", "ssd", "SSD", True),
        ("storage_type", "ssd", "HDD", False),
        ("processor", "ryzen7", "Ryzen 7", True),
    ],
)
def test_feature_meets_numeric_boolean_and_text_rules(key, wanted, actual, expected):
    assert feature_is_met(key, wanted, actual) is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [("laptop for coding", "laptop"), ("phone with 5G", "mobile"), ("smartphone", "mobile"), ("good camera", "Cameras")],
)
def test_detect_product_category(text, expected):
    assert detect_product_category(text) == expected


def test_products_are_ranked_by_requested_features_and_return_missing_and_recommendation():
    products = [
        _product("P1", "Basic laptop", "laptop", 52000, {"ram_gb": 16, "storage_gb": 512, "storage_type": "SSD"}),
        _product("P2", "Pro laptop", "laptop", 90000, {"ram_gb": 32, "storage_gb": 1024, "storage_type": "SSD"}),
        _product("P3", "Phone", "mobile", 30000, {"ram_gb": 32, "storage_gb": 1024, "storage_type": "SSD"}),
    ]
    parsed, results, recommendation = match_products(
        "laptop with 32GB RAM and 1TB SSD", None, products, DummyBackend(),
    )
    assert parsed["ram_gb"] == 32
    assert [r["name"] for r in results] == ["Pro laptop", "Basic laptop"]
    assert results[0]["missing_features"] == []
    assert "ram_gb" in results[1]["missing_features"]
    assert recommendation["name"] == "Pro laptop"
    assert "all requested features" in recommendation["reason"]


def test_max_price_is_optional_and_only_a_hard_filter_when_given():
    products = [
        _product("LOW", "Budget laptop", "laptop", 40000, {"ram_gb": 16}),
        _product("HIGH", "Premium laptop", "laptop", 90000, {"ram_gb": 32}),
    ]
    _, all_results, _ = match_products("laptop with 32GB RAM", None, products, DummyBackend())
    assert len(all_results) == 2
    _, limited, _ = match_products("laptop with 32GB RAM", 50000, products, DummyBackend())
    assert [row["name"] for row in limited] == ["Budget laptop"]


def test_unknown_category_compares_laptops_and_mobiles():
    products = [
        _product("L", "WorkBook", "laptop", 50000, {"ram_gb": 16}),
        _product("M", "Smartphone", "mobile", 30000, {"ram_gb": 16}),
    ]
    _, results, _ = match_products("device with 16GB RAM", None, products, DummyBackend())
    assert {row["name"] for row in results} == {"WorkBook", "Smartphone"}


def test_product_model_has_no_service_inventory_or_location_fields():
    columns = set(Product.__table__.columns.keys())
    assert columns == {"id", "code", "name", "brand", "category", "price", "specs", "description"}


def test_configured_product_weights_must_sum_to_one(monkeypatch):
    monkeypatch.setenv("PRODUCT_W_FEATURE", "0.6")
    monkeypatch.setenv("PRODUCT_W_SIMILARITY", "0.3")
    monkeypatch.setenv("PRODUCT_W_PRICE", "0.1")
    assert sum((ProductWeights.from_env().feature, ProductWeights.from_env().similarity, ProductWeights.from_env().price)) == pytest.approx(1.0)
    monkeypatch.setenv("PRODUCT_W_PRICE", "0.2")
    with pytest.raises(ValueError, match="sum to 1.0"):
        ProductWeights.from_env()


def test_vector_store_keeps_and_filters_both_item_types():
    from app.services.vector_store import VectorStore
    store = VectorStore()
    service_vector = np.zeros(384, dtype=np.float32); service_vector[0] = 1
    product_vector = np.zeros(384, dtype=np.float32); product_vector[1] = 1
    store.load([7], [service_vector], [7], [product_vector])
    query = np.zeros(384, dtype=np.float32); query[1] = 1
    assert store.similarity(query, "service")[0][0] == 7
    assert store.similarity(query, "service")[0][1] == 0
    assert store.similarity(query, "product")[0][0] == 7
    assert store.similarity(query, "product")[0][1] == 1
    assert len(store) == 2


def test_generated_catalog_and_golden_set_have_expected_sizes():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    products = json.loads((root / "data/products.json").read_text(encoding="utf-8"))
    services = json.loads((root / "data/services.json").read_text(encoding="utf-8"))
    golden = json.loads((root / "data/golden_queries.json").read_text(encoding="utf-8"))
    assert len(products) == 400
    product_counts = {category: sum(product["category"] == category for product in products)
                      for category in {product["category"] for product in products}}
    assert len(product_counts) == 8 and set(product_counts.values()) == {50}
    assert all(set(product) == {"code", "name", "brand", "category", "price", "specs", "description"} for product in products)
    assert sum(bool(query.get("expected_specs")) for query in golden) >= 20
    assert len(services) == 1000 and all(row["item_type"] == "service" for row in services)
    service_counts = {category: sum(row["category"] == category for row in services)
                      for category in {row["category"] for row in services}}
    assert len(service_counts) == 20 and set(service_counts.values()) == {50}
    assert all(row["description"].strip() for row in services)
    assert all(row["name"].strip() and row["provider_name"].strip() and row["city"].strip()
               and row["price"] > 0 and row["min_duration_hours"] and row["max_duration_hours"]
               for row in services)
    assert all(product["name"].strip() and product["brand"].strip() and product["description"].strip()
               and product["price"] > 0 and product["specs"]
               and all(value not in (None, "") for value in product["specs"].values())
               for product in products)
    assert len([q for q in golden if q.get("item_type") == "any"]) == 6
    assert all(sum(all(feature_is_met(k, v, product["specs"].get(k)) for k, v in query["expected_specs"].items())
                       for product in products if product["category"] == query["expected_category"]) >= 10
               for query in golden if query.get("expected_specs"))


def test_product_request_can_use_the_existing_match_api_without_service_fields(client):
    from app.database import get_session
    from tests.conftest import API_HEADERS

    session_gen = client.app.dependency_overrides[get_session]()
    session = next(session_gen)
    session.add(_product("API-NOCITY", "Mobility One", "mobile", 30000,
                         {"ram_gb": 8, "five_g": True, "camera_mp": 50}))
    session.commit()
    next(session_gen, None)
    response = client.post("/api/v1/match", json={
        "service_needed": "phone with 8GB RAM, 5G and 50MP camera",
        "item_type": "product",
    }, headers=API_HEADERS)
    assert response.status_code == 200
    result = response.json()["results"][0]
    assert response.json()["returned"] == 1
    assert result["matched_features"] == ["ram_gb", "five_g", "camera_mp"]
    assert result["parsed_specs"] == {"ram_gb": 8, "five_g": True, "camera_mp": 50}
    assert result["item_type"] == "product"
    assert not {"city", "stock", "available", "duration_hours"}.intersection(result)


def test_unified_match_returns_product_only_fields(client):
    from app.database import get_session
    from app.product_models import Product
    from tests.conftest import API_HEADERS

    session_gen = client.app.dependency_overrides[get_session]()
    session = next(session_gen)
    session.add(_product("API-LAP-1", "CodingBook Pro", "laptop", 70000,
                         {"ram_gb": 32, "storage_gb": 1024, "storage_type": "SSD"}))
    session.commit()
    session.close()
    try:
        next(session_gen)
    except StopIteration:
        pass

    response = client.post("/api/v1/match", json={
        "service_needed": "laptop with 32GB RAM and 1TB SSD", "item_type": "product", "budget": 80000,
    }, headers=API_HEADERS)
    assert response.status_code == 200
    payload = response.json()
    result = payload["results"][0]
    assert result["matched_features"] == ["ram_gb", "storage_gb", "storage_type"]
    assert result["missing_features"] == []
    assert not {"city", "duration_hours", "available", "stock"}.intersection(result)
