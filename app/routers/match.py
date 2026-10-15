"""POST /match – the full matching pipeline."""
from __future__ import annotations

import logging
import time

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session, select

from app.config import settings
from app.database import get_session
from app.models import CustomerRequest, MatchResult, Override, Service
from app.schemas import MatchRequest, MatchResponse, MatchResultItem
from app.security import require_api_key
from app.services.explanation_service import generate_reasons
from app.services.filter_service import FilterResult, apply_filters
from app.services.matching_service import compute_similarities
from app.services.no_result_service import main_blocker, zero_result_message
from app.services.ranking_service import rank_results

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/match", tags=["match"], dependencies=[Depends(require_api_key)])


@router.post("", response_model=MatchResponse)
def match(body: MatchRequest, request: Request, session: Session = Depends(get_session)) -> MatchResponse:
    """Run the 5-step matching pipeline and return ranked results."""
    t0 = time.monotonic()

    # ── Step 1: save customer request ──────────────────────────────────────
    cr = CustomerRequest(
        customer_ref=body.customer_ref,
        service_needed=body.service_needed,
        city=body.city,
        duration_hours=body.duration_hours,
        budget=body.budget,
        timeline=body.timeline,
        notes=body.notes,
    )
    session.add(cr)
    session.flush()  # get cr.id

    # ── Load overrides ──────────────────────────────────────────────────────
    overrides_db = session.exec(select(Override)).all()
    hidden_ids: set[int] = {ov.service_id for ov in overrides_db if ov.action == "hide"}
    pinned_ids: set[int] = {ov.service_id for ov in overrides_db if ov.action == "pin"}

    # ── Step 2: hard constraint filter ─────────────────────────────────────
    all_services: list[Service] = session.exec(select(Service)).all()
    eligible_frs, ineligible_frs = apply_filters(
        all_services, body.city, body.duration_hours, body.budget, hidden_ids, body.item_type
    )

    # ── Step 3: similarity search & min-similarity threshold ───────────────
    store = request.app.state.vector_store
    backend = request.app.state.embedding_backend

    _query_vec, kept_frs, similarities, query_categories, _, _ = compute_similarities(
        eligible_frs, store, backend, body.service_needed, body.notes, settings.min_similarity,
        getattr(request.app.state, "category_index", None), body.item_type,
        settings.outside_category_min_similarity,
        settings.in_category_min_similarity,
    )

    # ── Step 4: weighted ranking with pin overrides ─────────────────────────
    ranked = rank_results(kept_frs, similarities, body.city, body.duration_hours, body.budget, pinned_ids)
    eligible_count = len(ranked)
    ranked = ranked[:body.limit]

    # ── Step 5: generate reasons + build response ───────────────────────────
    result_items: list[MatchResultItem] = []

    for rr in ranked:
        reasons = generate_reasons(rr, body.city, body.budget)
        if (rr.filter_result.service.item_type, rr.filter_result.service.category) in query_categories:
            reasons = [f"Matches the {rr.filter_result.service.category} category", *reasons[:2]]
        mr = MatchResult(
            request_id=cr.id,
            service_id=rr.filter_result.service.id,
            score=rr.score,
            similarity=rr.similarity,
            rank=rr.rank,
            reasons=reasons,
            eligible=True,
            violations=[],
        )
        session.add(mr)
        session.flush()

        svc = rr.filter_result.service
        result_items.append(
            MatchResultItem(
                match_id=mr.id,
                rank=rr.rank,
                service_id=svc.id,
                code=svc.code,
                name=svc.name,
                category=svc.category,
                item_type=svc.item_type,
                provider_name=svc.provider_name,
                city=svc.city,
                total_cost=rr.filter_result.total_cost,
                score=rr.score,
                similarity=rr.similarity,
                reasons=reasons,
                eligible=True,
                violations=[],
            )
        )

    # ── Optional: append ineligible services ───────────────────────────────
    if body.include_ineligible and eligible_count > 0:
        next_rank = len(result_items) + 1
        for ifr in ineligible_frs[: max(0, body.limit - len(result_items))]:
            mr = MatchResult(
                request_id=cr.id,
                service_id=ifr.service.id,
                score=0.0,
                similarity=0.0,
                rank=next_rank,
                reasons=[],
                eligible=False,
                violations=ifr.violations,
            )
            session.add(mr)
            session.flush()

            svc = ifr.service
            result_items.append(
                MatchResultItem(
                    match_id=mr.id,
                    rank=next_rank,
                    service_id=svc.id,
                    code=svc.code,
                    name=svc.name,
                    category=svc.category,
                    item_type=svc.item_type,
                    provider_name=svc.provider_name,
                    city=svc.city,
                    total_cost=ifr.total_cost,
                    score=0.0,
                    similarity=0.0,
                    reasons=[],
                    eligible=False,
                    violations=ifr.violations,
                )
            )
            next_rank += 1

    session.commit()

    # ── Determine message ──────────────────────────────────────────────────
    if eligible_count == 0:
        similarity_by_id = {service_id: similarity for service_id, similarity in store.similarity(_query_vec)}
        category, diagnosed_type, blocker = main_blocker(
            all_services, similarity_by_id, body.city, body.duration_hours,
            body.budget, hidden_ids, body.item_type,
        )
        message = zero_result_message(
            category, diagnosed_type, body.city, body.budget, body.duration_hours, blocker,
        )
    else:
        message = "ok"

    elapsed_ms = round((time.monotonic() - t0) * 1000, 1)
    logger.info(
        "match request_id=%d results=%d elapsed_ms=%.1f",
        cr.id,
        eligible_count,
        elapsed_ms,
    )

    return MatchResponse(
        request_id=cr.id,
        count=eligible_count,
        returned=len(result_items),
        message=message,
        results=result_items,
    )
