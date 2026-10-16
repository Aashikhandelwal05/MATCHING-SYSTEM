"""Unified category retrieval and soft-constraint reranking endpoint."""
from __future__ import annotations

import logging
import time
from typing import Any

import numpy as np
from fastapi import APIRouter, Depends, Request
from sqlmodel import Session, select

from app.config import settings
from app.database import get_session
from app.models import CustomerRequest, MatchResult, Override, Service
from app.product_models import Product
from app.schemas import MatchRequest, MatchResponse
from app.security import require_api_key
from app.services.product_matching import _product_text, detect_product_category
from app.services.retrieval_reranking import (
    compose_score, product_spec_score, rerank_semantics, service_constraint_score,
)
from app.services.spec_service import normalize_requested_specs, spec_reason

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/match", tags=["match"], dependencies=[Depends(require_api_key)])
RETRIEVAL_K = 25


def _service_text(item: Service) -> str:
    return f"{item.name}. {item.category} service. {item.description}. Provider: {item.provider_name}"


def _category_key(kind: str, item: Any) -> tuple[str, str]:
    return kind, str(item.category)


@router.post("", response_model=MatchResponse)
def match(body: MatchRequest, request: Request, session: Session = Depends(get_session)) -> MatchResponse:
    started = time.perf_counter()
    query = f"{body.service_needed} {body.notes or ''}".strip()
    backend = request.app.state.embedding_backend
    store = request.app.state.vector_store
    index = getattr(request.app.state, "category_index", None)
    query_vec = backend.embed([query])[0]

    selected_categories: set[tuple[str, str]] = set()
    top_category = None
    vague = False
    if index is not None:
        selected_categories, vague, top_category, _ = index.query_categories(
            query_vec, "any" if body.item_type == "any" else body.item_type,
        )
    kind = body.item_type
    detected_product = detect_product_category(query)
    if kind == "any":
        if top_category is not None and not vague:
            kinds = {entry[0] for entry in selected_categories}
            kind = "any" if len(kinds) > 1 else top_category[0]
            # Preserve cross-domain retrieval for explicit product/service intent.
            if detected_product and any(word in query.casefold() for word in
                                        ("repair", "wedding", "photograph", "trainer", "website", "design", "installation", "service")):
                kind = "any"
        else:
            kind = "product" if detected_product else "any"

    if body.item_type == "service" and top_category and top_category[0] == "service":
        selected_categories = {top_category}
    elif body.item_type == "product":
        if detected_product:
            selected_categories = {("product", detected_product)}
        elif top_category and top_category[0] == "product":
            selected_categories = {top_category}
    elif kind in ("service", "product") and top_category and top_category[0] == kind:
        selected_categories = {top_category}

    if not selected_categories and not vague and top_category:
        selected_categories = {top_category}
    if vague:
        selected_categories = set()

    services = session.exec(select(Service).where(Service.item_type == "service")).all() if kind in ("service", "any") else []
    products = session.exec(select(Product)).all() if kind in ("product", "any") else []
    hidden = {row.service_id for row in session.exec(select(Override).where(Override.action == "hide")).all()}
    pinned = {row.service_id for row in session.exec(select(Override).where(Override.action == "pin")).all()}

    # Only category and hidden status are hard filters. Other preferences are
    # applied below as soft scores, so near matches can fill the requested list.
    groups: dict[tuple[str, str], list[tuple[Any, float, str]]] = {}
    service_similarities = dict(store.similarity(query_vec, "service"))
    product_similarities = dict(store.similarity(query_vec, "product"))
    for item in services:
        key = _category_key("service", item)
        if item.id in hidden or (selected_categories and key not in selected_categories):
            continue
        groups.setdefault(key, []).append((item, service_similarities.get(item.id, 0.0), _service_text(item)))
    for item in products:
        key = _category_key("product", item)
        if selected_categories and key not in selected_categories:
            continue
        groups.setdefault(key, []).append((item, product_similarities.get(item.id, 0.0), _product_text(item)))

    requested_specs, _required_specs = normalize_requested_specs(body.specs, body.required_specs, query)
    ceiling = body.max_price if body.max_price is not None else body.budget
    candidates: list[dict[str, Any]] = []
    category_listing_count = sum(len(rows) for rows in groups.values())
    domain_rows: dict[str, list[tuple[Any, float, str]]] = {"service": [], "product": []}
    for (domain, _category), rows in groups.items():
        domain_rows[domain].extend(rows)
    for domain, rows in domain_rows.items():
        # Stage 1: top 25 per routed domain by normalized bi-encoder cosine.
        rows.sort(key=lambda row: row[1], reverse=True)
        rows = rows[:RETRIEVAL_K]
        semantic_scores = rerank_semantics(query, [row[2] for row in rows], [row[1] for row in rows])
        for (item, bi_score, text), semantic in zip(rows, semantic_scores):
            if domain == "service":
                filter_score, tier, notes = service_constraint_score(item, body.city, body.budget, body.duration_hours)
                cost = item.price * body.duration_hours if item.price_type == "hourly" and body.duration_hours else item.price
                specs, matched, missing = item.specs or {}, [], []
                admin_score = 1.0 if item.id in pinned else 0.0
            else:
                filter_score, matched, missing = product_spec_score(item.specs or {}, requested_specs)
                tier = "exact" if not missing else "relaxed"
                notes = []
                if ceiling is not None and item.price > ceiling:
                    tier = "relaxed"
                    over = (item.price - ceiling) / ceiling
                    filter_score = max(0.0, filter_score - (0.20 if over <= 0.25 else min(0.45, 0.20 + (over - 0.25) * 0.5)))
                    notes.append(f"{over:.0%} above maximum price")
                cost, specs, admin_score = item.price, item.specs or {}, 0.0
            final = compose_score(float(semantic), float(filter_score), admin_score)
            candidates.append({
                "item": item, "kind": domain, "semantic": float(semantic), "bi_score": float(bi_score),
                "filter_score": float(filter_score), "tier": tier, "notes": notes,
                "matched": matched, "missing": missing, "cost": float(cost), "specs": specs,
                "final": final,
            })

    # Exact preference first, then composite score; pinned services lead within tier.
    candidates.sort(key=lambda row: (row["tier"] == "exact",
                                     row["kind"] == "service" and row["item"].id in pinned,
                                     row["final"], row["semantic"]), reverse=True)
    selected = candidates[:body.limit]

    customer = CustomerRequest(
        customer_ref=body.customer_ref, service_needed=body.service_needed,
        city=body.city or "", duration_hours=body.duration_hours, budget=body.budget or 0.0,
        timeline=body.timeline, notes=body.notes,
    )
    session.add(customer)
    session.flush()
    results: list[dict[str, Any]] = []
    for rank, row in enumerate(selected, 1):
        item = row["item"]
        explanation = (f"{row['tier'].title()} match; semantic relevance {row['semantic']:.2f}; "
                       f"constraint/spec score {row['filter_score']:.2f}")
        reasons: list[str] = []
        if _category_key(row["kind"], item) in selected_categories:
            reasons.append(f"Matches the {item.category} category")
        if row["kind"] == "service":
            reasons.extend([explanation, *row["notes"][:2]])
            reasons = reasons[:3]
            result = {
                "match_id": None, "rank": rank, "service_id": item.id, "code": item.code,
                "name": item.name, "category": item.category, "item_type": "service",
                "provider_name": item.provider_name, "city": item.city,
                "total_cost": row["cost"], "score": round(row["final"], 2),
                "similarity": row["semantic"], "reasons": reasons,
                "eligible": row["tier"] == "exact", "violations": row["notes"],
                "specs": {}, "spec_matches": [], "parsed_specs": {},
            }
            persisted = MatchResult(
                request_id=customer.id, service_id=item.id, score=row["final"],
                similarity=row["semantic"], rank=rank, reasons=reasons,
                eligible=result["eligible"], violations=result["violations"],
            )
            session.add(persisted)
            session.flush()
            result["match_id"] = persisted.id
        else:
            spec_matches = [{"spec": name, "wanted": requested_specs[name], "actual": item.specs.get(name),
                             "score": 1.0 if name in row["matched"] else 0.0} for name in requested_specs]
            reasons.extend([spec_reason(match) for match in spec_matches[:2]])
            reasons.insert(0, explanation)
            result = {
                "rank": rank, "product_id": item.id, "code": item.code, "name": item.name,
                "category": item.category, "brand": item.brand, "item_type": "product",
                "price": item.price, "specs": item.specs, "spec_matches": spec_matches,
                "parsed_specs": requested_specs, "matched_features": row["matched"],
                "missing_features": row["missing"], "score": round(row["final"], 2),
                "similarity": row["semantic"], "reasons": reasons[:3],
                "semantic_score": row["semantic"], "filter_or_spec_score": row["filter_score"],
                "final_score": round(row["final"], 2), "match_tier": row["tier"], "explanation": explanation,
            }
        result.update({
            "semantic_score": row["semantic"], "filter_or_spec_score": row["filter_score"],
            "final_score": round(row["final"], 2), "match_tier": row["tier"],
            "explanation": explanation,
        })
        results.append(result)
    session.commit()
    elapsed_ms = (time.perf_counter() - started) * 1000
    logger.info("match request_id=%d candidates=%d returned=%d latency_ms=%.2f",
                customer.id, len(candidates), len(results), elapsed_ms)
    return MatchResponse(request_id=customer.id, count=category_listing_count, returned=len(results),
                         message="ok" if results else "No visible listings in the selected category.", results=results)
