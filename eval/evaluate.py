"""evaluate.py – Precision@5 on golden_queries.json.

Runs each golden query through the matching pipeline directly (no HTTP).
Usage:
    python eval/evaluate.py [--backend dummy|sentence_transformers]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# Allow running from project root
sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncio
from sqlmodel import Session, select

from app.config import settings
from app.database import create_db_and_tables, engine
from app.models import Embedding, Override, Service
from app.services.embedding import get_backend
from app.services.explanation_service import generate_reasons
from app.services.filter_service import apply_filters
from app.services.matching_service import compute_similarities
from app.services.ranking_service import rank_results
from app.services.vector_store import VectorStore

GOLDEN_FILE = Path(__file__).parent.parent / "data" / "golden_queries.json"
K = 5


async def run_query(
    query: dict,
    session: Session,
    store: VectorStore,
    backend,
) -> list[dict]:
    """Run one query through the pipeline, return top-K results."""
    overrides_db = session.exec(select(Override)).all()
    hidden_ids = {ov.service_id for ov in overrides_db if ov.action == "hide"}
    pinned_ids = {ov.service_id for ov in overrides_db if ov.action == "pin"}

    all_services = session.exec(select(Service)).all()
    eligible_frs, _ = apply_filters(
        all_services,
        query["city"],
        query["duration_hours"],
        query["budget"],
        hidden_ids,
    )

    _, kept_frs, similarities = compute_similarities(
        eligible_frs,
        store,
        backend,
        query["service_needed"],
        query.get("notes"),
        settings.min_similarity,
    )

    ranked = rank_results(kept_frs, similarities, query["city"], query["duration_hours"], query["budget"], pinned_ids)
    top_k = ranked[:K]
    return [
        {
            "rank": r.rank,
            "name": r.filter_result.service.name,
            "category": r.filter_result.service.category,
            "score": r.score,
        }
        for r in top_k
    ]


async def main(backend_name: str) -> None:
    os.environ["EMBEDDING_BACKEND"] = backend_name

    create_db_and_tables()
    backend = get_backend(backend_name, settings.embedding_model)

    # Load vector store
    store = VectorStore()
    with Session(engine) as session:
        services = session.exec(select(Service)).all()
        if not services:
            print("ERROR: No services in database. Run scripts/seed_db.py first.")
            return

        svc_ids, vecs = [], []
        for svc in services:
            emb = session.exec(select(Embedding).where(Embedding.service_id == svc.id)).first()
            if emb:
                import numpy as np
                vec = np.frombuffer(emb.vector, dtype=np.float32).copy()
                svc_ids.append(svc.id)
                vecs.append(vec)
        store.load(svc_ids, vecs)

    golden = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))
    print(f"\nEvaluating {len(golden)} queries with backend={backend_name}\n")
    print(f"{'#':>3}  {'Query':<55} {'P@5':>5}  Top-3 results")
    print("-" * 100)

    precisions = []
    zero_result_count = 0

    with Session(engine) as session:
        for i, query in enumerate(golden, 1):
            results = await run_query(query, session, store, backend)
            relevant_cats = set(query["relevant_categories"])

            if not results:
                zero_result_count += 1
                prec = None
                prec_str = " N/A"
            else:
                hits = sum(1 for r in results if r["category"] in relevant_cats)
                prec = hits / len(results)
                precisions.append(prec)
                prec_str = f"{prec:.2f}"

            query_text = query["service_needed"][:53]
            top3 = ", ".join(f"{r['name'][:20]}({r['category'][:8]})" for r in results[:3])
            print(f"{i:>3}. {query_text:<55} {prec_str:>5}  {top3}")

    print("-" * 100)
    if precisions:
        avg = sum(precisions) / len(precisions)
        print(f"\nAverage Precision@{K}: {avg:.4f}  ({len(precisions)} queries evaluated)")
    else:
        print(f"\nNo queries returned results.")
    if zero_result_count:
        print(f"Queries with zero results: {zero_result_count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="sentence_transformers", choices=["dummy", "sentence_transformers"])
    args = parser.parse_args()
    asyncio.run(main(args.backend))
