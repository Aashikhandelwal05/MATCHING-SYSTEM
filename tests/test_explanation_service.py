"""Tests for explanation_service.py."""
from __future__ import annotations

import pytest
from app.services.explanation_service import generate_reasons
from app.services.filter_service import FilterResult
from app.services.ranking_service import RankedResult
from app.models import Service


def make_ranked_result(similarity: float = 0.75, **svc_kwargs) -> RankedResult:
    defaults = dict(
        id=1, code="SVC-001", name="Test Plumbing", category="Plumbing",
        description="desc", provider_name="Provider",
        city="Jaipur", remote_available=False,
        price_type="hourly", price=500.0,
        min_duration_hours=1.0, max_duration_hours=5.0,
        available=True, available_days="Mon-Fri", rating=4.5,
    )
    defaults.update(svc_kwargs)
    svc = Service(**defaults)
    fr = FilterResult(service=svc, eligible=True, violations=[], total_cost=1500.0)
    return RankedResult(
        filter_result=fr,
        similarity=similarity,
        score=78.0,
        price_score=0.85,
        location_score=1.0,
        rating_score=0.9,
        duration_fit=0.8,
        rank=1,
    )


def test_reasons_count_between_2_and_3():
    rr = make_ranked_result()
    reasons = generate_reasons(rr, "Jaipur", 2000.0)
    assert 2 <= len(reasons) <= 3


def test_no_empty_reason_strings():
    rr = make_ranked_result()
    reasons = generate_reasons(rr, "Jaipur", 2000.0)
    for r in reasons:
        assert r.strip() != "", "Reason must not be empty"


def test_similarity_in_first_reason():
    rr = make_ranked_result(similarity=0.82)
    reasons = generate_reasons(rr, "Jaipur", 2000.0)
    assert "0.82" in reasons[0]


def test_city_reason_present():
    rr = make_ranked_result()
    reasons = generate_reasons(rr, "Jaipur", 2000.0)
    assert any("Jaipur" in r or "remote" in r.lower() for r in reasons)


def test_remote_reason_for_remote_service():
    rr = make_ranked_result(city="Delhi", remote_available=True)
    reasons = generate_reasons(rr, "Jaipur", 2000.0)
    assert any("remote" in r.lower() for r in reasons)


def test_budget_reason_when_within_budget():
    rr = make_ranked_result()  # total_cost = 1500
    reasons = generate_reasons(rr, "Jaipur", 3000.0)
    assert any("budget" in r.lower() or "within" in r.lower() or "1,500" in r or "1500" in r for r in reasons)


def test_always_at_most_3_reasons():
    rr = make_ranked_result(rating=4.9, remote_available=True)
    reasons = generate_reasons(rr, "Delhi", 5000.0)
    assert len(reasons) <= 3
