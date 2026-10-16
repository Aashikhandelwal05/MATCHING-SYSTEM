"""seed_db.py – loads data/services.csv into the database.

Safe to run multiple times (existing codes are not duplicated; embeddings are refreshed).
Usage:
    python scripts/seed_db.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

# Allow running from project root
sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
from sqlmodel import Session, delete, select

from app.config import settings
from app.database import create_db_and_tables, engine
from app.models import Embedding, MatchResult, Feedback, Override, Service
from app.product_models import Product
from app.services.ingestion_service import _product_listing_text
from app.schemas import ServiceCreate
from app.services.embedding import get_backend
from app.services.ingestion_service import ingest_service, refresh_service_embedding
from app.services.vector_store import VectorStore


DATA_FILE = Path(__file__).parent.parent / "data" / "services.csv"
PRODUCT_FILE = Path(__file__).parent.parent / "data" / "products.json"


def main() -> None:
    create_db_and_tables()
    backend = get_backend(settings.embedding_backend, settings.embedding_model)
    store = VectorStore()

    inserted = 0
    refreshed = 0
    skipped = 0

    with open(DATA_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    with Session(engine) as session:
        # Migrate the old mixed services table without disturbing service rows.
        valid_service_codes = {row["code"] for row in rows}
        stale_rows = session.exec(select(Service).where(Service.item_type != "service")).all()
        stale_rows += [row for row in session.exec(select(Service)).all() if row.code not in valid_service_codes and row not in stale_rows]
        stale_ids = [row.id for row in stale_rows]
        if stale_ids:
            match_ids = [row.id for row in session.exec(select(MatchResult).where(MatchResult.service_id.in_(stale_ids))).all()]
            if match_ids:
                session.exec(delete(Feedback).where(Feedback.match_id.in_(match_ids)))
                session.exec(delete(MatchResult).where(MatchResult.id.in_(match_ids)))
            session.exec(delete(Override).where(Override.service_id.in_(stale_ids)))
            session.exec(delete(Embedding).where(Embedding.service_id.in_(stale_ids)))
            session.exec(delete(Service).where(Service.id.in_(stale_ids)))
            print(f"Removed {len(stale_ids)} obsolete rows from services (including legacy products).")
        for row in rows:
            if row.get("specs"):
                row["specs"] = json.loads(row["specs"])
            else:
                row["specs"] = {}
            # Coerce types from CSV strings
            for bool_field in ("remote_available", "available"):
                row[bool_field] = row[bool_field].strip().lower() in ("true", "1", "yes")
            for float_field in ("price", "min_duration_hours", "max_duration_hours", "rating"):
                row[float_field] = float(row[float_field]) if row.get(float_field, "") != "" else None
            if row.get("stock", "") != "":
                row["stock"] = int(row["stock"])
            else:
                row["stock"] = None

            existing = session.exec(select(Service).where(Service.code == row["code"])).first()
            if existing:
                for key, value in row.items():
                    if hasattr(existing, key):
                        setattr(existing, key, value)
                refresh_service_embedding(existing, session, store, backend)
                refreshed += 1
                continue

            try:
                body = ServiceCreate.model_validate(row)
            except Exception as exc:
                print(f"  SKIP bad row {row.get('code', '?')}: {exc}")
                continue

            ingest_service(body, session, store, backend)
            inserted += 1
            print(f"  Inserted {body.code}")

        session.exec(delete(Embedding).where(Embedding.record_type == "product"))
        session.exec(delete(Product))
        product_rows = json.loads(PRODUCT_FILE.read_text(encoding="utf-8"))
        product_records = [Product(**row) for row in product_rows]
        session.add_all(product_records)
        session.flush()
        product_vectors = backend.embed([_product_listing_text(product) for product in product_records])
        for product, vector in zip(product_records, product_vectors):
            session.add(Embedding(record_id=product.id, record_type="product",
                                  vector=vector.astype(np.float32).tobytes(),
                                  model_version=backend.model_version, service_id=None))
        session.commit()
        store.load_product_index([p.id for p in product_records], list(product_vectors))
        print(f"Products seeded: {len(product_records)}")

    print(f"\nDone. Inserted: {inserted}, Refreshed embeddings: {refreshed}, Skipped: {skipped}; services={len(rows)}, products={len(product_rows)}")


if __name__ == "__main__":
    main()
