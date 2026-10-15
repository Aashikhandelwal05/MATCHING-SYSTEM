"""Generate 2–3 human-readable reasons per match result."""
from __future__ import annotations

from app.services.ranking_service import RankedResult


def generate_reasons(result: RankedResult, request_city: str, budget: float) -> list[str]:
    """Build a list of 2–3 short reason strings for one ranked result."""
    svc = result.filter_result.service
    tc = result.filter_result.total_cost
    reasons: list[str] = []

    if svc.item_type == "product":
        reasons.append(f"Matches your request for {svc.category.lower()}")
        if tc <= budget:
            reasons.append("Price is within your budget")
        if svc.city.strip().lower() == request_city.strip().lower():
            reasons.append("In stock")
        elif svc.remote_available:
            reasons.append("Delivery available to your city")
        else:
            reasons.append("In stock")
        return reasons[:3]

    # 1. Similarity reason
    reasons.append(
        f"Matches your request for {svc.category.lower()} "
        f"(similarity {result.similarity:.2f})"
    )

    # 2. Cost vs budget
    if tc <= budget:
        reasons.append(
            f"Total cost ₹{tc:,.0f} is within your budget of ₹{budget:,.0f}"
        )

    # 3. Location / remote
    if svc.city.strip().lower() == request_city.strip().lower():
        reasons.append(f"Available in {svc.city}")
    elif svc.remote_available:
        reasons.append("Can work remotely")

    # 4. Rating (add only if we still need a third reason)
    if len(reasons) < 3 and svc.rating >= 4.0:
        reasons.append(f"Rated {svc.rating:.1f} out of 5")

    # Always cap at 3
    return reasons[:3]
