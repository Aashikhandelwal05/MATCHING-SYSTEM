"""Hard-constraint filter for services.

A service is eligible only when ALL constraints pass:
  1. available == True
  2. City match: service.city == request.city (case-insensitive) OR remote_available
  3. Duration: min_duration_hours <= request.duration_hours <= max_duration_hours
  4. Budget: total_cost <= request.budget

Services with an active *hide* override are excluded entirely (even when
include_ineligible=True).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.models import Service


@dataclass
class FilterResult:
    service: Service
    eligible: bool
    violations: list[str] = field(default_factory=list)
    total_cost: float = 0.0


def compute_total_cost(service: Service, duration_hours: float) -> float:
    """Total cost in INR."""
    if service.price_type == "hourly":
        return service.price * duration_hours
    return service.price  # fixed


def check_service(service: Service, city: str, duration_hours: float, budget: float) -> FilterResult:
    """Run all hard constraints and return a FilterResult."""
    violations: list[str] = []
    total_cost = compute_total_cost(service, duration_hours)

    if not service.available:
        violations.append("not available")

    # Location: city match or remote
    if service.city.strip().lower() != city.strip().lower() and not service.remote_available:
        violations.append("city mismatch")

    # Duration window
    if duration_hours < service.min_duration_hours:
        violations.append("duration not supported")
    elif duration_hours > service.max_duration_hours:
        violations.append("duration not supported")

    # Budget
    if total_cost > budget:
        violations.append("outside budget")

    return FilterResult(
        service=service,
        eligible=(len(violations) == 0),
        violations=violations,
        total_cost=total_cost,
    )


def apply_filters(
    services: list[Service],
    city: str,
    duration_hours: float,
    budget: float,
    hidden_service_ids: set[int],
) -> tuple[list[FilterResult], list[FilterResult]]:
    """Partition services into (eligible, ineligible).

    Hidden services are excluded from both lists entirely.
    """
    eligible: list[FilterResult] = []
    ineligible: list[FilterResult] = []

    for svc in services:
        if svc.id in hidden_service_ids:
            continue  # hidden overrides exclude the service everywhere
        result = check_service(svc, city, duration_hours, budget)
        if result.eligible:
            eligible.append(result)
        else:
            ineligible.append(result)

    return eligible, ineligible
