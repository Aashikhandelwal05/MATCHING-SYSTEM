"""Tests for ranking_service.py."""
from __future__ import annotations

import pytest
from app.services.filter_service import FilterResult
from app.services.ranking_service import rank_results, _price_score, _duration_fit
from app.models import Service


def make_service(**kwargs) -> Service:
    defaults = dict(
        id=1, code="SVC-001", name="Test", category="Plumbing",
        description="desc", provider_name="Provider",
        city="Jaipur", remote_available=False,
        price_type="hourly", price=500.0,
        min_duration_hours=1.0, max_duration_hours=5.0,
        available=True, available_days="Mon-Fri", rating=4.0,
    )
    defaults.update(kwargs)
    return Service(**defaults)


def make_fr(service: Service, total_cost: float) -> FilterResult:
    return FilterResult(service=service, eligible=True, violations=[], total_cost=total_cost)


# ── Score bounds ─────────────────────────────────────────────────────────────

def test_scores_between_0_and_100():
    svc = make_service()
    fr = make_fr(svc, 1500.0)
    results = rank_results([fr], [0.75], "Jaipur", 3.0, 5000.0, pinned_service_ids=set())
    assert len(results) == 1
    assert 0.0 <= results[0].score <= 100.0


def test_cheaper_scores_higher_same_similarity():
    """With identical similarity, the cheaper service should rank first."""
    svc_cheap = make_service(id=1, code="SVC-001", price=200.0)
    svc_exp = make_service(id=2, code="SVC-002", price=800.0)
    fr_cheap = make_fr(svc_cheap, 200.0 * 3)
    fr_exp = make_fr(svc_exp, 800.0 * 3)
    results = rank_results([fr_cheap, fr_exp], [0.7, 0.7], "Jaipur", 3.0, 5000.0, pinned_service_ids=set())
    # cheap should be rank 1
    assert results[0].filter_result.service.id == 1


def test_higher_rated_scores_better_same_similarity_and_price():
    svc_low = make_service(id=1, code="SVC-001", rating=3.0, price=400.0)
    svc_high = make_service(id=2, code="SVC-002", rating=4.8, price=400.0)
    fr_low = make_fr(svc_low, 1200.0)
    fr_high = make_fr(svc_high, 1200.0)
    results = rank_results([fr_low, fr_high], [0.7, 0.7], "Jaipur", 3.0, 5000.0, pinned_service_ids=set())
    assert results[0].filter_result.service.id == 2


def test_results_sorted_descending():
    svcs = [make_service(id=i, code=f"SVC-{i:03d}", rating=float(i)) for i in range(1, 5)]
    frs = [make_fr(s, 1500.0) for s in svcs]
    sims = [0.8, 0.6, 0.7, 0.5]
    results = rank_results(frs, sims, "Jaipur", 3.0, 5000.0, pinned_service_ids=set())
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)


def test_pinned_service_comes_first():
    svc_normal = make_service(id=1, code="SVC-001", rating=4.9)
    svc_pinned = make_service(id=2, code="SVC-002", rating=3.0)
    fr_normal = make_fr(svc_normal, 1000.0)
    fr_pinned = make_fr(svc_pinned, 1000.0)
    results = rank_results(
        [fr_normal, fr_pinned], [0.9, 0.3],
        "Jaipur", 3.0, 5000.0, pinned_service_ids={2}
    )
    assert results[0].filter_result.service.id == 2  # pinned first
    assert results[0].rank == 1


def test_ranks_are_sequential():
    frs = [make_fr(make_service(id=i, code=f"SVC-{i:03d}"), 1000.0) for i in range(1, 6)]
    sims = [0.9, 0.8, 0.7, 0.6, 0.5]
    results = rank_results(frs, sims, "Jaipur", 3.0, 5000.0, pinned_service_ids=set())
    assert [r.rank for r in results] == list(range(1, 6))


# ── Sub-score helper functions ───────────────────────────────────────────────

def test_price_score_cheap_is_high():
    assert _price_score(100.0, 1000.0) > _price_score(900.0, 1000.0)


def test_price_score_clamped():
    score = _price_score(0.0, 1000.0)
    assert 0.5 <= score <= 1.0
    score2 = _price_score(10000.0, 1000.0)
    assert 0.5 <= score2 <= 1.0


def test_duration_fit_at_midpoint():
    """Duration at midpoint → maximum fit score."""
    df = _duration_fit(3.0, 1.0, 5.0)  # midpoint = 3
    assert df == pytest.approx(1.0)


def test_duration_fit_decreases_away_from_midpoint():
    df_center = _duration_fit(3.0, 1.0, 5.0)
    df_edge = _duration_fit(5.0, 1.0, 5.0)
    assert df_center > df_edge
