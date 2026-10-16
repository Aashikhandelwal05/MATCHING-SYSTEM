"""Product-specific matching and data-generation contracts."""
from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.models import Service
from app.schemas import MatchRequest, ServiceCreate
from app.services.filter_service import apply_filters, check_service
from app.services.ranking_service import rank_results
from app.services.filter_service import FilterResult
from app.services.explanation_service import generate_reasons
from app.services.spec_service import score_specs
from scripts.generate_dummy_data import generate_products, generate_services


def product(**overrides) -> Service:
    values = dict(id=500, code="PRD-TEST", name="Test Camera", category="Cameras", description="", provider_name="Canon", city="Jaipur", remote_available=False, item_type="product", stock=3, price_type="fixed", price=30000, min_duration_hours=None, max_duration_hours=None, available=True, available_days="Mon-Sun", rating=4.5)
    values.update(overrides)
    return Service(**values)


def test_product_validation_and_no_duration_rules():
    base = dict(code="PRD-V", name="Camera", category="Cameras", provider_name="Canon", city="Jaipur", item_type="product", stock=0, price_type="fixed", price=1000)
    assert ServiceCreate(**base).stock == 0
    for change in ({"stock": -1}, {"price_type": "hourly"}, {"min_duration_hours": 1}):
        with pytest.raises(ValidationError):
            ServiceCreate(**{**base, **change})


def test_product_stock_city_delivery_and_duration_behaviour():
    assert not check_service(product(stock=0), "Jaipur", 2, 50000).eligible
    assert check_service(product(city="Delhi", remote_available=True), "Jaipur", 2, 50000).eligible
    assert not check_service(product(city="Delhi", remote_available=False), "Jaipur", 2, 50000).eligible
    assert check_service(product(), "Jaipur", 9999, 50000).eligible


def test_no_duration_request_and_item_type_filter():
    service = Service(id=1, code="SVC-X", name="Plumber", category="Plumbing", description="", provider_name="P", city="Jaipur", remote_available=False, item_type="service", stock=None, price_type="hourly", price=500, min_duration_hours=1, max_duration_hours=2, available=True, available_days="Mon-Fri", rating=4)
    prod = product(id=2)
    eligible, _ = apply_filters([service, prod], "Jaipur", None, 50000, set(), "product")
    assert [r.service.id for r in eligible] == [2]
    assert MatchRequest(service_needed="plumber", city="Jaipur", budget=1000).duration_hours is None


def test_mixed_ranked_list_and_product_duration_fit():
    service = Service(id=1, code="SVC-X", name="Camera rental", category="Photography", description="", provider_name="P", city="Jaipur", remote_available=False, item_type="service", stock=None, price_type="fixed", price=1000, min_duration_hours=1, max_duration_hours=2, available=True, available_days="Mon-Fri", rating=4)
    results = rank_results([FilterResult(service, True, [], 1000), FilterResult(product(id=2), True, [], 30000)], [0.9, 0.9], "Jaipur", None, 50000, set())
    assert {r.filter_result.service.item_type for r in results} == {"service", "product"}
    assert all(r.duration_fit == 1.0 for r in results)
    reasons = generate_reasons(results[1], "Jaipur", 50000)
    assert "In stock" in reasons
    assert "Price is within your budget" in reasons
    assert reasons[0] == "Matches your request for cameras"
    assert reasons[1] == "Price is within your budget"
    assert reasons[2] == "In stock"
    assert all("duration" not in reason.lower() for reason in reasons)


def test_generator_has_exact_listing_type_counts():
    rows = generate_services() + generate_products()
    assert len(rows) == 1400
    assert sum(row["item_type"] == "service" for row in rows) == 1000
    assert sum(row["item_type"] == "product" for row in rows) == 400
    assert all(len(row["specs"]) >= 3 for row in rows if row["item_type"] == "product")


def test_specs_rank_product_meeting_all_specs_above_partial_match():
    wanted = {"ram_gb": 16, "storage_gb": 512, "processor": "i5"}
    complete = product(id=11, specs={"ram_gb": 16, "storage_gb": 512, "processor": "Intel Core i5"})
    partial = product(id=12, specs={"ram_gb": 8, "storage_gb": 256, "processor": "Intel Core i7"})
    ranked = rank_results([FilterResult(partial, True, [], 30000), FilterResult(complete, True, [], 30000)], [0.8, 0.8], "Jaipur", None, 50000, set(), wanted)
    assert ranked[0].filter_result.service.id == 11
    assert ranked[0].spec_score == 1.0


def test_product_spec_weights_do_not_change_service_ranking():
    service = Service(id=1, code="SVC-W", name="Camera service", category="Photography", description="", provider_name="P", city="Jaipur", remote_available=False, item_type="service", stock=None, price_type="fixed", price=1000, min_duration_hours=1, max_duration_hours=2, available=True, available_days="Mon-Fri", rating=4)
    fr = FilterResult(service, True, [], 1000)
    baseline = rank_results([fr], [.7], "Jaipur", 1, 5000, set())[0].score
    with_requested = rank_results([fr], [.7], "Jaipur", 1, 5000, set(), {"ram_gb":16})[0].score
    assert baseline == with_requested
