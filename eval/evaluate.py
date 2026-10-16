"""Golden-query evaluation through the live FastAPI matching endpoint."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_FILE = ROOT / "data" / "golden_queries.json"
CHECKS = [
    {"service_needed": "plumber for water leak", "item_type": "service", "city": "Jaipur", "duration_hours": 2, "budget": 3000},
    {"service_needed": "laptop with 32GB RAM and 1TB SSD", "item_type": "product", "budget": 200000},
    {"service_needed": "light laptop i7 16GB RAM", "item_type": "product", "budget": 120000},
    {"service_needed": "phone with 8GB RAM, 5G and 50MP camera", "item_type": "product", "budget": 40000},
    {"service_needed": "camera for a wedding shoot", "item_type": "any", "city": "Delhi", "budget": 60000},
]


def main(backend_name: str) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    os.environ["EMBEDDING_BACKEND"] = backend_name
    sys.path.insert(0, str(ROOT))
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.config import settings
    from app.services.spec_service import required_spec_satisfied

    queries = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))
    api_headers = {"X-API-Key": settings.api_key}
    service_p, product_p, mixed_p, spec_p = [], [], [], []
    precision_at_10, reciprocal_ranks, hits_at_10, latencies_ms = [], [], [], []
    empty = 0
    with TestClient(create_app()) as client:
        print(f"Evaluating {len(queries)} golden queries through POST /api/v1/match with {backend_name}\n")
        for i, query in enumerate(queries, 1):
            request_started = time.perf_counter()
            response = client.post("/api/v1/match", json=query, headers=api_headers)
            latencies_ms.append((time.perf_counter() - request_started) * 1000)
            if response.status_code != 200:
                print(f"{i:02}. ERROR {response.status_code}: {response.text[:180]}")
                continue
            rows = response.json()["results"][:5]
            cats = set(query.get("relevant_categories", [query.get("expected_category", "")]))
            p_at5 = sum(row.get("category") in cats for row in rows) / min(5, len(rows)) if rows else 0.0
            rows10 = response.json()["results"][:10]
            relevant_ranks = [rank for rank, row in enumerate(rows10, 1) if row.get("category") in cats]
            precision_at_10.append(sum(row.get("category") in cats for row in rows10) / min(10, len(rows10)) if rows10 else 0.0)
            reciprocal_ranks.append(1.0 / relevant_ranks[0] if relevant_ranks else 0.0)
            hits_at_10.append(float(bool(relevant_ranks)))
            if not rows:
                empty += 1
            kind = query.get("item_type", "service")
            (service_p if kind == "service" else product_p if kind == "product" else mixed_p).append(p_at5)
            expected = query.get("expected_specs")
            if expected is not None:
                spec_score = (sum(all(required_spec_satisfied(k, v, row.get("specs", {}).get(k)) for k, v in expected.items()) for row in rows)
                              / min(5, len(rows))) if rows else 0.0
                spec_p.append(spec_score)
            else:
                spec_score = None
            print(f"{i:02}. P@5={p_at5:.2f} spec={spec_score if spec_score is not None else '-'} {query['service_needed'][:58]}")

        def avg(values: list[float]) -> float:
            return sum(values) / len(values) if values else 0.0
        print("\nService Precision@5: {:.4f} ({} queries)".format(avg(service_p), len(service_p)))
        print("Product Precision@5: {:.4f} ({} queries)".format(avg(product_p), len(product_p)))
        print("Spec precision@5: {:.4f} ({} queries)".format(avg(spec_p), len(spec_p)))
        print("Mixed-query average: {:.4f} ({} queries)".format(avg(mixed_p), len(mixed_p)))
        print(f"Empty queries: {empty}")
        print("Precision@10: {:.4f}".format(avg(precision_at_10)))
        print("MRR@10: {:.4f}".format(avg(reciprocal_ranks)))
        print("Hit Rate@10: {:.4f}".format(avg(hits_at_10)))
        print("Average endpoint latency: {:.2f} ms".format(avg(latencies_ms)))

        print("\nFive requested API examples (top 3 results):")
        for request in CHECKS:
            response = client.post("/api/v1/match", json=request, headers=api_headers)
            payload = response.json()
            payload["returned"] = min(3, len(payload.get("results", [])))
            payload["results"] = payload.get("results", [])[:3]
            print(f"\nREQUEST {json.dumps(request, ensure_ascii=False)}")
            print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="sentence_transformers", choices=["dummy", "sentence_transformers"])
    args = parser.parse_args()
    main(args.backend)
