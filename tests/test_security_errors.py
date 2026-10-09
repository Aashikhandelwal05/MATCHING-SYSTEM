"""Security and error-handling tests."""
from __future__ import annotations

import pytest
from tests.conftest import API_HEADERS

MATCH_BODY = {
    "service_needed": "need a plumber",
    "city": "Jaipur",
    "duration_hours": 2.0,
    "budget": 3000.0,
}


# ── API Key checks ────────────────────────────────────────────────────────────

def test_missing_api_key_returns_401(client):
    resp = client.post("/api/v1/match", json=MATCH_BODY)
    assert resp.status_code == 401


def test_wrong_api_key_returns_401(client):
    resp = client.post("/api/v1/match", json=MATCH_BODY, headers={"X-API-Key": "wrong-key"})
    assert resp.status_code == 401


def test_correct_api_key_accepted(client):
    resp = client.post("/api/v1/match", json=MATCH_BODY, headers=API_HEADERS)
    assert resp.status_code == 200


def test_health_endpoint_no_key_required(client):
    resp = client.get("/health")
    assert resp.status_code == 200


def test_versioned_health_endpoint_no_key_required(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200


def test_openapi_declares_api_key_header_security_scheme(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schemes = response.json()["components"]["securitySchemes"]
    assert any(
        scheme["type"] == "apiKey"
        and scheme["in"] == "header"
        and scheme["name"] == "X-API-Key"
        for scheme in schemes.values()
    )


# ── Input validation ──────────────────────────────────────────────────────────

def test_bad_body_returns_422(client):
    resp = client.post("/api/v1/match", json={"garbage": True}, headers=API_HEADERS)
    assert resp.status_code == 422


def test_missing_required_field_422(client):
    resp = client.post("/api/v1/match",
                       json={"city": "Jaipur", "duration_hours": 2.0},
                       headers=API_HEADERS)
    assert resp.status_code == 422


def test_unknown_record_id_404(client):
    resp = client.get("/api/v1/records/999999", headers=API_HEADERS)
    assert resp.status_code == 404


def test_duplicate_service_409(client):
    body = {
        "code": "SVC-SEC01",
        "name": "Security Test",
        "category": "Plumbing",
        "description": "test",
        "provider_name": "Prov",
        "city": "Jaipur",
        "remote_available": False,
        "price_type": "hourly",
        "price": 300.0,
        "min_duration_hours": 1.0,
        "max_duration_hours": 5.0,
        "available": True,
        "available_days": "Mon-Fri",
        "rating": 4.0,
    }
    client.post("/api/v1/records", json=body, headers=API_HEADERS)
    resp = client.post("/api/v1/records", json=body, headers=API_HEADERS)
    assert resp.status_code == 409


# ── Error responses never expose tracebacks ───────────────────────────────────

def test_no_traceback_in_401(client):
    resp = client.post("/api/v1/match", json=MATCH_BODY, headers={"X-API-Key": "bad"})
    body = resp.text
    assert "Traceback" not in body
    assert "traceback" not in body


def test_no_traceback_in_422(client):
    resp = client.post("/api/v1/match", json={"garbage": True}, headers=API_HEADERS)
    body = resp.text
    assert "Traceback" not in body


def test_no_traceback_in_404(client):
    resp = client.get("/api/v1/records/999999", headers=API_HEADERS)
    body = resp.text
    assert "Traceback" not in body


def test_error_response_is_json(client):
    resp = client.post("/api/v1/match", json=MATCH_BODY, headers={"X-API-Key": "bad"})
    assert resp.headers["content-type"].startswith("application/json")
    data = resp.json()
    assert "detail" in data
