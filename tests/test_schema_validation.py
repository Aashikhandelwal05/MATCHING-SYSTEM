"""Validation rules for service creation, bulk rows, and match requests."""
from __future__ import annotations

import io
import json

import pytest
from pydantic import ValidationError

from app.schemas import MatchRequest, ServiceCreate
from tests.conftest import API_HEADERS


VALID_SERVICE = {
    "code": "SVC-VALID",
    "name": "Valid Service",
    "category": "Plumbing",
    "description": "A valid service description",
    "provider_name": "Valid Provider",
    "city": "Jaipur",
    "price_type": "hourly",
    "price": 500.0,
    "min_duration_hours": 1.0,
    "max_duration_hours": 3.0,
    "rating": 4.0,
}


def test_service_create_accepts_valid_values_and_strips_text():
    service = ServiceCreate(**{**VALID_SERVICE, "name": "  Valid Service  ", "city": " Jaipur "})
    assert service.name == "Valid Service"
    assert service.city == "Jaipur"


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("price", 0, "greater than 0"),
        ("min_duration_hours", 0, "greater than 0"),
        ("max_duration_hours", 0, "greater than 0"),
        ("max_duration_hours", 0.5, "greater than or equal"),
        ("rating", 5.1, "less than or equal to 5"),
        ("code", "x" * 51, "at most 50"),
        ("name", "x" * 151, "at most 150"),
        ("provider_name", "x" * 151, "at most 150"),
        ("category", "x" * 81, "at most 80"),
        ("city", "x" * 81, "at most 80"),
        ("description", "x" * 2001, "at most 2000"),
    ],
)
def test_service_create_rejects_invalid_values(field, value, message):
    with pytest.raises(ValidationError, match=message):
        ServiceCreate(**{**VALID_SERVICE, field: value})


def test_match_request_accepts_valid_values_and_strips_text():
    request = MatchRequest(
        service_needed="  repair plumbing  ", city=" Jaipur ", duration_hours=1, budget=1000,
        customer_ref=" customer-1 ", notes=" note ", limit=500,
    )
    assert request.service_needed == "repair plumbing"
    assert request.city == "Jaipur"
    assert request.customer_ref == "customer-1"
    assert request.notes == "note"


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("service_needed", "x" * 501, "at most 500"),
        ("city", "x" * 81, "at most 80"),
        ("customer_ref", "x" * 101, "at most 100"),
        ("notes", "x" * 1001, "at most 1000"),
        ("limit", 0, "greater than or equal to 1"),
        ("limit", 501, "less than or equal to 500"),
    ],
)
def test_match_request_rejects_invalid_values(field, value, message):
    with pytest.raises(ValidationError, match=message):
        MatchRequest(**{
            "service_needed": "repair plumbing",
            "city": "Jaipur",
            "duration_hours": 1,
            "budget": 1000,
            field: value,
        })


def test_bulk_upload_skips_invalid_row_and_reports_row_number(client):
    rows = [
        {**VALID_SERVICE, "code": "SVC-BULK-GOOD"},
        {**VALID_SERVICE, "code": "SVC-BULK-BAD", "price": 0},
    ]
    response = client.post(
        "/api/v1/records/bulk",
        headers=API_HEADERS,
        files={"file": ("services.json", io.BytesIO(json.dumps(rows).encode()), "application/json")},
    )
    assert response.status_code == 200
    assert response.json()["inserted"] == 1
    assert response.json()["errors"][0]["row"] == 2
    assert "greater than 0" in response.json()["errors"][0]["reason"]
