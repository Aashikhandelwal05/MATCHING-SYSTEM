"""Diagnosis and wording for requests that produce no eligible matches."""
from __future__ import annotations

from app.config import settings
from app.models import Service
from app.services.filter_service import compute_total_cost


def main_blocker(
    services: list[Service],
    similarities: dict[int, float],
    city: str,
    duration_hours: float | None,
    budget: float,
    hidden_ids: set[int],
    item_type: str,
) -> tuple[str, str, str]:
    """Return the best semantic category and the largest sequential blocker."""
    scope = [s for s in services if item_type == "any" or s.item_type == item_type]
    if not scope:
        return "matching listings", item_type if item_type != "any" else "service", "similarity"

    best = max(scope, key=lambda s: similarities.get(s.id, 0.0))
    category = best.category
    candidates = [s for s in scope if s.category == category]
    blockers: dict[str, int] = {}

    # Count exclusive removals in pipeline order to identify the main blocker.
    blockers["availability"] = sum(s.id in hidden_ids or not s.available for s in candidates)
    candidates = [s for s in candidates if s.id not in hidden_ids and s.available]
    if item_type in ("product", "any"):
        blockers["stock"] = sum(s.item_type == "product" and (s.stock is None or s.stock <= 0) for s in candidates)
        candidates = [s for s in candidates if s.item_type != "product" or (s.stock is not None and s.stock > 0)]
    blockers["city"] = sum(s.city.strip().lower() != city.strip().lower() and not s.remote_available for s in candidates)
    candidates = [s for s in candidates if s.city.strip().lower() == city.strip().lower() or s.remote_available]
    if duration_hours is not None:
        blockers["duration"] = sum(
            s.item_type == "service" and (
                s.min_duration_hours is None or s.max_duration_hours is None
                or duration_hours < s.min_duration_hours or duration_hours > s.max_duration_hours
            ) for s in candidates
        )
        candidates = [s for s in candidates if s.item_type == "product" or (
            s.min_duration_hours is not None and s.max_duration_hours is not None
            and s.min_duration_hours <= duration_hours <= s.max_duration_hours
        )]
    blockers["budget"] = sum(compute_total_cost(s, duration_hours) > budget for s in candidates)
    candidates = [s for s in candidates if compute_total_cost(s, duration_hours) <= budget]
    blockers["similarity"] = sum(similarities.get(s.id, 0.0) < settings.min_similarity for s in candidates)

    blocker = max(blockers, key=blockers.get) if blockers and max(blockers.values()) > 0 else "similarity"
    return category, best.item_type, blocker


def zero_result_message(
    category: str,
    item_type: str,
    city: str,
    budget: float,
    duration_hours: float | None,
    blocker: str,
) -> str:
    noun = "products" if item_type == "product" else "services"
    if blocker == "city":
        return f"No {category} {noun} in {city}. Try a nearby city or delivery."
    if blocker == "budget":
        return f"No {category} {noun} in {city} within a budget of {budget:,.0f}. Try a higher budget."
    if blocker == "duration":
        return f"No {category} {noun} in {city} support a duration of {duration_hours:g} hours. Try a different duration."
    if blocker == "stock":
        return f"No {category} products are in stock in {city}. Try delivery from another city."
    if blocker == "availability":
        return f"No {category} {noun} are currently available in {city}. Try another city or time."
    return f"No {category} {noun} matched your request in {city}. Try different wording."
