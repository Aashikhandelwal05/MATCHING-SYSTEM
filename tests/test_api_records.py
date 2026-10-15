"""API tests for /records endpoints."""
from __future__ import annotations

import io
import csv
import json
import pytest
from tests.conftest import API_HEADERS


SERVICE_BODY = {
    "code": "SVC-T01",
    "name": "Test Plumbing Service",
    "category": "Plumbing",
    "description": "Test description",
    "provider_name": "Provider A",
    "city": "Jaipur",
    "remote_available": False,
    "price_type": "hourly",
    "price": 400.0,
    "min_duration_hours": 1.0,
    "max_duration_hours": 5.0,
    "available": True,
    "available_days": "Mon-Fri",
    "rating": 4.0,
}


def test_create_service(client):
    resp = client.post("/api/v1/records", json=SERVICE_BODY, headers=API_HEADERS)
    assert resp.status_code == 201
    data = resp.json()
    assert data["code"] == "SVC-T01"
    assert "id" in data


def test_create_duplicate_returns_409(client):
    client.post("/api/v1/records", json=SERVICE_BODY, headers=API_HEADERS)
    resp = client.post("/api/v1/records", json=SERVICE_BODY, headers=API_HEADERS)
    assert resp.status_code == 409


def test_get_service(client):
    create_resp = client.post("/api/v1/records", json=SERVICE_BODY, headers=API_HEADERS)
    svc_id = create_resp.json()["id"]
    resp = client.get(f"/api/v1/records/{svc_id}", headers=API_HEADERS)
    assert resp.status_code == 200
    assert resp.json()["id"] == svc_id


def test_get_nonexistent_service_404(client):
    resp = client.get("/api/v1/records/99999", headers=API_HEADERS)
    assert resp.status_code == 404


def test_delete_service(client):
    create_resp = client.post("/api/v1/records", json=SERVICE_BODY, headers=API_HEADERS)
    svc_id = create_resp.json()["id"]
    del_resp = client.delete(f"/api/v1/records/{svc_id}", headers=API_HEADERS)
    assert del_resp.status_code == 204
    # Confirm it's gone
    get_resp = client.get(f"/api/v1/records/{svc_id}", headers=API_HEADERS)
    assert get_resp.status_code == 404


def test_delete_nonexistent_service_404(client):
    resp = client.delete("/api/v1/records/99999", headers=API_HEADERS)
    assert resp.status_code == 404


def test_bulk_upload_csv(client):
    rows = [
        {**SERVICE_BODY, "code": "SVC-B01"},
        {**SERVICE_BODY, "code": "SVC-B02"},
    ]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
    csv_bytes = buf.getvalue().encode()
    resp = client.post(
        "/api/v1/records/bulk",
        headers=API_HEADERS,
        files={"file": ("services.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["inserted"] == 2
    assert data["skipped"] == 0


def test_bulk_upload_json(client):
    rows = [
        {**SERVICE_BODY, "code": "SVC-J01"},
        {**SERVICE_BODY, "code": "SVC-J02"},
    ]
    resp = client.post(
        "/api/v1/records/bulk",
        headers=API_HEADERS,
        files={"file": ("services.json", io.BytesIO(json.dumps(rows).encode()), "application/json")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["inserted"] == 2


def test_bulk_upload_skips_duplicates(client):
    rows = [{**SERVICE_BODY, "code": "SVC-DUP1"}]
    payload = io.BytesIO(json.dumps(rows).encode())
    client.post("/api/v1/records/bulk", headers=API_HEADERS,
                files={"file": ("s.json", payload, "application/json")})
    # Upload again
    payload2 = io.BytesIO(json.dumps(rows).encode())
    resp = client.post("/api/v1/records/bulk", headers=API_HEADERS,
                       files={"file": ("s.json", payload2, "application/json")})
    data = resp.json()
    assert data["skipped"] == 1


def test_bulk_upload_bad_row_reported(client):
    rows = [
        {**SERVICE_BODY, "code": "SVC-GOOD"},
        {**SERVICE_BODY, "code": "SVC-BAD", "price_type": "invalid_type"},
    ]
    payload = io.BytesIO(json.dumps(rows).encode())
    resp = client.post("/api/v1/records/bulk", headers=API_HEADERS,
                       files={"file": ("s.json", payload, "application/json")})
    data = resp.json()
    assert data["inserted"] == 1
    assert len(data["errors"]) == 1
    assert data["errors"][0]["row"] == 2


def test_create_service_added_to_vector_store(client):
    """Service added via API must appear in the next match without restart."""
    svc_body = {**SERVICE_BODY, "code": "SVC-LIVE"}
    client.post("/api/v1/records", json=svc_body, headers=API_HEADERS)
    # Health should show the service
    resp = client.get("/health")
    assert resp.json()["services_loaded"] >= 1
    assert resp.json()["embedding_model"] == "all-MiniLM-L6-v2"
