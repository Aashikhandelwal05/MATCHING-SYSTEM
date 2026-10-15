"""seed_db.py – loads data/services.csv into the database.

Safe to run multiple times (existing codes are not duplicated; embeddings are refreshed).
Usage:
    python scripts/seed_db.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

# Allow running from project root
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlmodel import Session, select

from app.config import settings
from app.database import create_db_and_tables, engine
from app.models import Service
from app.schemas import ServiceCreate
from app.services.embedding import get_backend
from app.services.ingestion_service import ingest_service, refresh_service_embedding
from app.services.vector_store import VectorStore


DATA_FILE = Path(__file__).parent.parent / "data" / "services.csv"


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
        for row in rows:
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

    print(f"\nDone. Inserted: {inserted}, Refreshed embeddings: {refreshed}, Skipped: {skipped}")


if __name__ == "__main__":
    main()
