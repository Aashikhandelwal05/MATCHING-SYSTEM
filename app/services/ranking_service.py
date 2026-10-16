"""Weighted score computation and result sorting.

Score formula (all sub-scores in [0, 1]):
    score = W_SIMILARITY * similarity
          + W_PRICE      * price_score
          + W_LOCATION   * location_score
          + W_RATING     * rating_score
          + W_DURATION   * duration_fit

Final score = 100 * weighted_sum, rounded to 2 decimal places.

Pin overrides make pinned eligible services sort first (by score among
themselves), followed by non-pinned eligible services.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.config import settings
from app.services.filter_service import FilterResult
from app.services.spec_service import score_specs


@dataclass
class RankedResult:
    filter_result: FilterResult
    similarity: float
    score: float          # 0–100
    price_score: float
    location_score: float
    rating_score: float
    duration_fit: float
    pinned: bool = False
    rank: int = 0
    spec_score: float = 0.0
    spec_matches: list[dict] = field(default_factory=list)


def _price_score(total_cost: float, budget: float) -> float:
    """Cheaper is better; capped between 0.5 and 1.0."""
    if budget <= 0:
        return 0.5
    raw = 1.0 - 0.5 * (total_cost / budget)
    return max(0.5, min(1.0, raw))


def _location_score(service_city: str, request_city: str, remote_available: bool) -> float:
    """1.0 for same city, 0.6 for remote."""
    if service_city.strip().lower() == request_city.strip().lower():
        return 1.0
    if remote_available:
        return 0.6
    return 0.0  # should not happen – filtered out already


def _rating_score(rating: float) -> float:
    return rating / 5.0


def _duration_fit(duration: float, min_dur: float, max_dur: float) -> float:
    """How close the requested duration is to the midpoint of the service range."""
    midpoint = (min_dur + max_dur) / 2.0
    span = max_dur - min_dur + 1.0   # +1 to avoid division by zero
    raw = 1.0 - abs(duration - midpoint) / span
    return max(0.0, min(1.0, raw))


def rank_results(
    filter_results: list[FilterResult],
    similarities: list[float],
    request_city: str,
    duration_hours: float | None,
    budget: float,
    pinned_service_ids: set[int],
    requested_specs: dict | None = None,
) -> list[RankedResult]:
    """Compute weighted scores, apply pin reordering, assign ranks."""
    ranked: list[RankedResult] = []

    for fr, sim in zip(filter_results, similarities):
        svc = fr.service
        tc = fr.total_cost

        ps = _price_score(tc, budget)
        ls = _location_score(svc.city, request_city, svc.remote_available)
        rs = _rating_score(svc.rating)
        df = 1.0 if (svc.item_type == "product" or duration_hours is None) else _duration_fit(duration_hours, svc.min_duration_hours, svc.max_duration_hours)
        requested = requested_specs or {}
        spec_score, spec_matches = score_specs(svc.specs, requested) if svc.item_type == "product" and requested else (0.0, [])
        if svc.item_type == "product" and requested:
            weighted = (
                settings.w_spec_similarity * sim + settings.w_spec * spec_score
                + settings.w_spec_price * ps + settings.w_spec_location * ls
                + settings.w_spec_rating * rs
            )
        else:
            weighted = (
            settings.w_similarity * sim
            + settings.w_price * ps
            + settings.w_location * ls
            + settings.w_rating * rs
            + settings.w_duration * df
            )
        final_score = round(100.0 * weighted, 2)

        rr = RankedResult(
            filter_result=fr,
            similarity=sim,
            score=final_score,
            price_score=ps,
            location_score=ls,
            rating_score=rs,
            duration_fit=df,
            spec_score=spec_score,
            spec_matches=spec_matches,
            pinned=(svc.id in pinned_service_ids),
        )
        ranked.append(rr)

    # Sort: pinned first (sorted by score desc among themselves),
    # then non-pinned (sorted by score desc)
    pinned = sorted([r for r in ranked if r.pinned], key=lambda r: r.score, reverse=True)
    non_pinned = sorted([r for r in ranked if not r.pinned], key=lambda r: r.score, reverse=True)
    sorted_results = pinned + non_pinned

    # Assign 1-based ranks
    for i, r in enumerate(sorted_results):
        r.rank = i + 1

    return sorted_results
