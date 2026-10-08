"""Tests for filter_service.py – each constraint must fail correctly."""
from __future__ import annotations

import pytest
from app.services.filter_service import check_service, apply_filters, compute_total_cost
from app.models import Service


def make_service(**kwargs) -> Service:
    defaults = dict(
        id=1, code="SVC-001", name="Test Service", category="Plumbing",
        description="A test service", provider_name="Provider A",
        city="Jaipur", remote_available=False,
        price_type="hourly", price=500.0,
        min_duration_hours=1.0, max_duration_hours=5.0,
        available=True, available_days="Mon-Fri", rating=4.0,
    )
    defaults.update(kwargs)
    return Service(**defaults)


# ── Eligibility checks ───────────────────────────────────────────────────────

def test_fully_eligible():
    svc = make_service()
    result = check_service(svc, "Jaipur", 3.0, 2000.0)
    assert result.eligible
    assert result.violations == []


def test_city_mismatch_not_remote():
    svc = make_service(city="Delhi", remote_available=False)
    result = check_service(svc, "Jaipur", 3.0, 2000.0)
    assert not result.eligible
    assert "city mismatch" in result.violations


def test_city_mismatch_but_remote_allowed():
    """Different city but remote_available=True → eligible."""
    svc = make_service(city="Delhi", remote_available=True)
    result = check_service(svc, "Jaipur", 3.0, 2000.0)
    assert result.eligible
    assert result.violations == []


def test_city_case_insensitive():
    svc = make_service(city="jaipur")
    result = check_service(svc, "JAIPUR", 3.0, 2000.0)
    assert result.eligible


def test_duration_below_min():
    svc = make_service(min_duration_hours=2.0, max_duration_hours=5.0)
    result = check_service(svc, "Jaipur", 0.5, 2000.0)
    assert not result.eligible
    assert "duration not supported" in result.violations


def test_duration_above_max():
    svc = make_service(min_duration_hours=1.0, max_duration_hours=3.0)
    result = check_service(svc, "Jaipur", 5.0, 2000.0)
    assert not result.eligible
    assert "duration not supported" in result.violations


def test_duration_at_boundary():
    """Exact min and max boundaries should be eligible."""
    svc = make_service(min_duration_hours=2.0, max_duration_hours=4.0)
    assert check_service(svc, "Jaipur", 2.0, 9999.0).eligible
    assert check_service(svc, "Jaipur", 4.0, 9999.0).eligible


def test_budget_exceeded_hourly():
    svc = make_service(price_type="hourly", price=500.0)
    result = check_service(svc, "Jaipur", 3.0, 1000.0)  # cost = 1500 > 1000
    assert not result.eligible
    assert "outside budget" in result.violations


def test_budget_exceeded_fixed():
    svc = make_service(price_type="fixed", price=5000.0)
    result = check_service(svc, "Jaipur", 3.0, 3000.0)  # fixed cost = 5000 > 3000
    assert not result.eligible
    assert "outside budget" in result.violations


def test_budget_fixed_within():
    svc = make_service(price_type="fixed", price=3000.0)
    result = check_service(svc, "Jaipur", 3.0, 5000.0)
    assert result.eligible


def test_unavailable_service():
    svc = make_service(available=False)
    result = check_service(svc, "Jaipur", 3.0, 2000.0)
    assert not result.eligible
    assert "not available" in result.violations


def test_multiple_violations():
    svc = make_service(available=False, city="Mumbai", price=10000.0)
    result = check_service(svc, "Jaipur", 3.0, 1000.0)
    assert not result.eligible
    assert len(result.violations) >= 2


# ── apply_filters with hidden service ────────────────────────────────────────

def test_hidden_service_excluded():
    svc1 = make_service(id=1, code="SVC-001")
    svc2 = make_service(id=2, code="SVC-002")
    eligible, ineligible = apply_filters([svc1, svc2], "Jaipur", 3.0, 5000.0, hidden_service_ids={1})
    service_ids = [f.service.id for f in eligible + ineligible]
    assert 1 not in service_ids
    assert 2 in service_ids


def test_hidden_service_not_in_ineligible():
    """Hidden services must not appear in ineligible list either."""
    svc = make_service(id=99, code="SVC-099", available=False)
    eligible, ineligible = apply_filters([svc], "Jaipur", 3.0, 5000.0, hidden_service_ids={99})
    assert all(f.service.id != 99 for f in eligible + ineligible)


def test_compute_total_cost_hourly():
    svc = make_service(price_type="hourly", price=400.0)
    assert compute_total_cost(svc, 3.0) == pytest.approx(1200.0)


def test_compute_total_cost_fixed():
    svc = make_service(price_type="fixed", price=15000.0)
    assert compute_total_cost(svc, 10.0) == pytest.approx(15000.0)
