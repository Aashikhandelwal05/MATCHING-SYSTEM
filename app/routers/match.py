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
from app.services.ranking_service import rank_results

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/match", tags=["match"], dependencies=[Depends(require_api_key)])


@router.post("", response_model=MatchResponse)
async def match(body: MatchRequest, request: Request, session: Session = Depends(get_session)) -> MatchResponse:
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
        all_services, body.city, body.duration_hours, body.budget, hidden_ids
    )

    # ── Step 3: similarity search & min-similarity threshold ───────────────
    store = request.app.state.vector_store
    backend = request.app.state.embedding_backend

    _query_vec, kept_frs, similarities = compute_similarities(
        eligible_frs, store, backend, body.service_needed, body.notes, settings.min_similarity
    )

    # ── Step 4: weighted ranking with pin overrides ─────────────────────────
    ranked = rank_results(kept_frs, similarities, body.city, body.duration_hours, body.budget, pinned_ids)

    # Apply limit
    if body.limit is not None:
        ranked = ranked[:body.limit]

    # ── Step 5: generate reasons + build response ───────────────────────────
    result_items: list[MatchResultItem] = []

    for rr in ranked:
        reasons = generate_reasons(rr, body.city, body.budget)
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
    if body.include_ineligible:
        next_rank = len(result_items) + 1
        for ifr in ineligible_frs:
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
    eligible_count = len(ranked)
    if eligible_count == 0:
        if not kept_frs and eligible_frs:
            message = "No services are similar enough to the request"
        elif not eligible_frs:
            message = "No services match the budget and city"
        else:
            message = "No eligible services found"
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
        message=message,
        results=result_items,
    )
