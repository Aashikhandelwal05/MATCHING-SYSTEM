"""API tests for feedback and admin override endpoints."""
from __future__ import annotations

import pytest
from tests.conftest import API_HEADERS


SERVICE_BODY = {
    "code": "SVC-FA01",
    "name": "Test Electrical Service",
    "category": "Electrical Repair",
    "description": "Electrical wiring repair and maintenance",
    "provider_name": "ElecPro",
    "city": "Delhi",
    "remote_available": False,
    "price_type": "hourly",
    "price": 500.0,
    "min_duration_hours": 1.0,
    "max_duration_hours": 6.0,
    "available": True,
    "available_days": "Mon-Sat",
    "rating": 4.2,
}

MATCH_BODY = {
    "service_needed": "I need electrical wiring fixed",
    "city": "Delhi",
    "duration_hours": 2.0,
    "budget": 5000.0,
}


def seed_service(client, body=None):
    body = body or SERVICE_BODY
    resp = client.post("/api/v1/records", json=body, headers=API_HEADERS)
    assert resp.status_code == 201
    return resp.json()


def get_match_id(client) -> int:
    resp = client.post("/api/v1/match", json=MATCH_BODY, headers=API_HEADERS)
    data = resp.json()
    assert data["count"] > 0, "Expected at least one match result for feedback test"
    return data["results"][0]["match_id"]


# ── Feedback tests ───────────────────────────────────────────────────────────

def test_feedback_valid_action(client):
    seed_service(client)
    match_id = get_match_id(client)
    resp = client.post("/api/v1/feedback", json={"match_id": match_id, "action": "click"}, headers=API_HEADERS)
    assert resp.status_code == 201
    assert resp.json()["action"] == "click"


def test_feedback_all_valid_actions(client):
    seed_service(client)
    match_id = get_match_id(client)
    for action in ("click", "save", "accept", "reject"):
        resp = client.post("/api/v1/feedback", json={"match_id": match_id, "action": action}, headers=API_HEADERS)
        assert resp.status_code == 201


def test_feedback_unknown_match_404(client):
    resp = client.post("/api/v1/feedback", json={"match_id": 99999, "action": "click"}, headers=API_HEADERS)
    assert resp.status_code == 404


def test_feedback_invalid_action_422(client):
    seed_service(client)
    match_id = get_match_id(client)
    resp = client.post("/api/v1/feedback", json={"match_id": match_id, "action": "like"}, headers=API_HEADERS)
    assert resp.status_code == 422


# ── Admin override tests ──────────────────────────────────────────────────────

def test_admin_pin_override(client):
    svc = seed_service(client)
    svc_id = svc["id"]
    resp = client.post("/api/v1/admin/override", json={"service_id": svc_id, "action": "pin"}, headers=API_HEADERS)
    assert resp.status_code == 201
    assert resp.json()["action"] == "pin"


def test_admin_hide_override(client):
    svc = seed_service(client)
    svc_id = svc["id"]
    resp = client.post("/api/v1/admin/override", json={"service_id": svc_id, "action": "hide"}, headers=API_HEADERS)
    assert resp.status_code == 201


def test_admin_hide_excludes_from_match(client):
    svc = seed_service(client)
    svc_id = svc["id"]

    # Confirm it appears in results first
    resp_before = client.post("/api/v1/match", json=MATCH_BODY, headers=API_HEADERS)
    ids_before = [r["service_id"] for r in resp_before.json()["results"]]
    assert svc_id in ids_before

    # Hide it
    client.post("/api/v1/admin/override", json={"service_id": svc_id, "action": "hide"}, headers=API_HEADERS)

    # Should no longer appear
    resp_after = client.post("/api/v1/match", json={**MATCH_BODY, "include_ineligible": True}, headers=API_HEADERS)
    ids_after = [r["service_id"] for r in resp_after.json()["results"]]
    assert svc_id not in ids_after


def test_admin_pin_makes_service_first(client):
    svc1 = seed_service(client, {**SERVICE_BODY, "code": "SVC-P1", "rating": 3.0})
    svc2_body = {**SERVICE_BODY, "code": "SVC-P2", "rating": 4.9, "provider_name": "Provider B"}
    svc2 = seed_service(client, svc2_body)

    # Pin the lower-rated service
    client.post("/api/v1/admin/override", json={"service_id": svc1["id"], "action": "pin"}, headers=API_HEADERS)

    resp = client.post("/api/v1/match", json=MATCH_BODY, headers=API_HEADERS)
    results = resp.json()["results"]
    if len(results) >= 2:
        assert results[0]["service_id"] == svc1["id"]


def test_admin_delete_override(client):
    svc = seed_service(client)
    svc_id = svc["id"]
    client.post("/api/v1/admin/override", json={"service_id": svc_id, "action": "hide"}, headers=API_HEADERS)
    del_resp = client.delete(f"/api/v1/admin/override/{svc_id}", headers=API_HEADERS)
    assert del_resp.status_code == 204


def test_admin_delete_nonexistent_override_404(client):
    resp = client.delete("/api/v1/admin/override/99999", headers=API_HEADERS)
    assert resp.status_code == 404


def test_admin_unknown_service_404(client):
    resp = client.post("/api/v1/admin/override", json={"service_id": 99999, "action": "pin"}, headers=API_HEADERS)
    assert resp.status_code == 404


def test_admin_invalid_action_422(client):
    svc = seed_service(client)
    resp = client.post("/api/v1/admin/override",
                       json={"service_id": svc["id"], "action": "boost"},
                       headers=API_HEADERS)
    assert resp.status_code == 422
