"""Upsert only the standalone product catalog; service rows are untouched."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
from sqlmodel import Session, delete, select

from app.database import create_db_and_tables, engine
from app.models import Embedding
from app.product_models import Product
from app.config import settings
from app.services.embedding import get_backend
from app.services.ingestion_service import _product_listing_text

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "products.json"


def main() -> None:
    create_db_and_tables()
    backend = get_backend(settings.embedding_backend, settings.embedding_model)
    rows = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    with Session(engine) as session:
        # Products now live only in their own table. Rebuild that product
        # catalog while leaving every row in services untouched.
        session.exec(delete(Embedding).where(Embedding.record_type == "product"))
        session.exec(delete(Product))
        products = [Product(**row) for row in rows]
        session.add_all(products)
        session.flush()
        vectors = backend.embed([_product_listing_text(product) for product in products])
        session.add_all(Embedding(record_id=product.id, record_type="product",
                                  vector=vector.astype(np.float32).tobytes(),
                                  model_version=backend.model_version, service_id=None)
                        for product, vector in zip(products, vectors))
        session.commit()
        print(f"Products loaded: {len(session.exec(select(Product)).all())}")


if __name__ == "__main__":
    main()
