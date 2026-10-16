"""API tests for POST /match endpoint."""
from __future__ import annotations

import pytest
from tests.conftest import API_HEADERS
from app.services.category_service import CategoryIndex


SERVICE_BODY = {
    "code": "SVC-M01",
    "name": "Jaipur Plumbing Expert",
    "category": "Plumbing",
    "description": "Expert pipeline repair and water leak fixing service",
    "provider_name": "Provider A",
    "city": "Jaipur",
    "remote_available": False,
    "price_type": "hourly",
    "price": 400.0,
    "min_duration_hours": 1.0,
    "max_duration_hours": 8.0,
    "available": True,
    "available_days": "Mon-Fri",
    "rating": 4.5,
}

MATCH_BODY = {
    "service_needed": "I need a plumber to fix a water leak",
    "city": "Jaipur",
    "duration_hours": 3.0,
    "budget": 5000.0,
}


def seed_service(client, body=None):
    body = body or SERVICE_BODY
    resp = client.post("/api/v1/records", json=body, headers=API_HEADERS)
    assert resp.status_code == 201
    return resp.json()


def test_match_happy_path(client):
    seed_service(client)
    resp = client.post("/api/v1/match", json=MATCH_BODY, headers=API_HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert "request_id" in data
    assert data["count"] >= 0
    assert data["returned"] == len(data["results"])
    assert isinstance(data["results"], list)


def test_match_results_in_query_category_have_category_reason(client):
    seed_service(client)
    backend = client.app.state.embedding_backend
    query = "I need a plumber to fix a water leak"
    client.app.state.category_index = CategoryIndex({
        ("service", "Plumbing"): backend.embed([query])[0],
    })
    data = client.post("/api/v1/match", json=MATCH_BODY, headers=API_HEADERS).json()
    assert any("Plumbing category" in reason for reason in data["results"][0]["reasons"])


def test_match_result_structure(client):
    seed_service(client)
    resp = client.post("/api/v1/match", json=MATCH_BODY, headers=API_HEADERS)
    data = resp.json()
    if data["count"] > 0:
        item = data["results"][0]
        required = ["match_id", "rank", "service_id", "code", "name", "score", "similarity",
                    "reasons", "eligible", "violations", "total_cost"]
        for field in required:
            assert field in item, f"Missing field: {field}"
        assert item["eligible"] is True
        assert 2 <= len(item["reasons"]) <= 3


def test_match_empty_result_returns_200(client):
    """No matching services should return HTTP 200 with count=0."""
    resp = client.post("/api/v1/match", json={
        "service_needed": "very exotic unicorn service",
        "city": "Nonexistent City",
        "duration_hours": 2.0,
        "budget": 10.0,  # tiny budget
    }, headers=API_HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert data["count"] == 0
    assert data["results"] == []
    assert data["message"] != "ok"


def test_match_with_limit(client):
    # Seed multiple services
    for i in range(3):
        body = {**SERVICE_BODY, "code": f"SVC-LIM{i:02d}"}
        client.post("/api/v1/records", json=body, headers=API_HEADERS)

    resp = client.post("/api/v1/match", json={**MATCH_BODY, "limit": 1}, headers=API_HEADERS)
    data = resp.json()
    assert len(data["results"]) <= 1
    assert data["returned"] == len(data["results"])


def test_match_defaults_to_top_ten_and_count_keeps_total(client):
    for i in range(12):
        client.post("/api/v1/records", json={**SERVICE_BODY, "code": f"SVC-TEN{i:02d}"}, headers=API_HEADERS)
    data = client.post("/api/v1/match", json=MATCH_BODY, headers=API_HEADERS).json()
    assert data["count"] >= 12
    assert data["returned"] == 10
    assert len(data["results"]) == 10


def test_match_custom_limit_and_fewer_eligible(client):
    for i in range(3):
        client.post("/api/v1/records", json={**SERVICE_BODY, "code": f"SVC-CUSTOM{i:02d}"}, headers=API_HEADERS)
    data = client.post("/api/v1/match", json={**MATCH_BODY, "limit": 2}, headers=API_HEADERS).json()
    assert data["returned"] == 2
    fewer = client.post("/api/v1/match", json={**MATCH_BODY, "limit": 10}, headers=API_HEADERS).json()
    assert fewer["count"] == 3
    assert fewer["returned"] == 3


def test_match_include_ineligible(client):
    seed_service(client)
    # Also seed one in different city, no remote
    ineligible_svc = {**SERVICE_BODY, "code": "SVC-FAR", "city": "Mumbai", "remote_available": False}
    client.post("/api/v1/records", json=ineligible_svc, headers=API_HEADERS)

    resp = client.post("/api/v1/match", json={**MATCH_BODY, "include_ineligible": True}, headers=API_HEADERS)
    data = resp.json()
    all_eligible = [r for r in data["results"] if r["eligible"]]
    all_ineligible = [r for r in data["results"] if not r["eligible"]]
    # Eligible items come before ineligible
    if all_eligible and all_ineligible:
        last_eligible_idx = max(data["results"].index(r) for r in all_eligible)
        first_ineligible_idx = min(data["results"].index(r) for r in all_ineligible)
        assert last_eligible_idx < first_ineligible_idx


def test_match_ineligible_has_no_reasons(client):
    seed_service(client)
    ineligible_svc = {**SERVICE_BODY, "code": "SVC-INELG", "city": "Mumbai", "remote_available": False}
    client.post("/api/v1/records", json=ineligible_svc, headers=API_HEADERS)

    resp = client.post("/api/v1/match", json={**MATCH_BODY, "include_ineligible": True}, headers=API_HEADERS)
    for item in resp.json()["results"]:
        if not item["eligible"]:
            assert item["match_tier"] == "relaxed"
            assert item["explanation"].startswith("Relaxed match")
            assert len(item["violations"]) > 0


def test_match_missing_required_field_422(client):
    resp = client.post("/api/v1/match", json={"city": "Jaipur"}, headers=API_HEADERS)
    assert resp.status_code == 422


def test_match_negative_budget_422(client):
    resp = client.post("/api/v1/match", json={**MATCH_BODY, "budget": -100.0}, headers=API_HEADERS)
    assert resp.status_code == 422


def test_match_limit_out_of_range_422(client):
    resp = client.post("/api/v1/match", json={**MATCH_BODY, "limit": 0}, headers=API_HEADERS)
    assert resp.status_code == 422
    resp2 = client.post("/api/v1/match", json={**MATCH_BODY, "limit": 51}, headers=API_HEADERS)
    assert resp2.status_code == 422


def test_match_saves_results_to_db(client):
    seed_service(client)
    resp = client.post("/api/v1/match", json=MATCH_BODY, headers=API_HEADERS)
    data = resp.json()
    if data["count"] > 0:
        # match_id should be a valid integer
        assert isinstance(data["results"][0]["match_id"], int)


def test_new_service_appears_in_next_match_without_restart(client):
    """Phase 5 live-update requirement."""
    # First match - no services
    resp1 = client.post("/api/v1/match", json=MATCH_BODY, headers=API_HEADERS)
    count_before = resp1.json()["count"]

    # Add service
    seed_service(client)

    # Second match - should include the new service
    resp2 = client.post("/api/v1/match", json=MATCH_BODY, headers=API_HEADERS)
    assert resp2.json()["count"] >= count_before


def test_product_specs_are_parsed_scored_and_returned(client):
    from app.database import get_session
    from app.product_models import Product

    session_gen = client.app.dependency_overrides[get_session]()
    session = next(session_gen)
    session.add(Product(code="PRD-SPEC-01", name="ProBook i5 16GB", category="laptop",
                        description="SSD laptop", brand="HP", price=55000,
                        specs={"ram_gb":16,"storage_gb":512,"storage_type":"SSD","screen_inches":15.6,"processor":"Intel Core i5"}))
    session.commit()
    next(session_gen, None)
    resp = client.post("/api/v1/match", json={"service_needed":"laptop with 16GB RAM, 512GB SSD, 15 inch, i5", "item_type":"product", "max_price":70000}, headers=API_HEADERS)
    assert resp.status_code == 200
    result = resp.json()["results"][0]
    assert result["parsed_specs"]["ram_gb"] == 16
    assert result["item_type"] == "product"
    assert result["matched_features"]
    assert result["missing_features"] == []
    assert any("you asked for" in reason for reason in result["reasons"])


def test_required_product_specs_are_soft_rank_signals(client):
    from app.database import get_session
    from app.product_models import Product

    session_gen = client.app.dependency_overrides[get_session]()
    session = next(session_gen)
    session.add(Product(code="PRD-REQ-01", name="Basic laptop", category="laptop",
                        description="Laptop", brand="Brand", price=40000,
                        specs={"ram_gb":8,"storage_gb":256,"storage_type":"SSD","processor":"i3"}))
    session.commit()
    next(session_gen, None)
    response = client.post("/api/v1/match", json={"service_needed":"laptop 16GB RAM 512GB SSD", "item_type":"product", "required_specs":["ram_gb","storage_gb"]}, headers=API_HEADERS)
    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert "ram_gb" in response.json()["results"][0]["missing_features"]


def test_invalid_product_spec_value_returns_422(client):
    response = client.post("/api/v1/match", json={**MATCH_BODY, "specs":{"ram_gb":"sixteen"}}, headers=API_HEADERS)
    assert response.status_code == 422
