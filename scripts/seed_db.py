import csv
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlmodel import Session, select
from app.config import get_settings
from app.database import create_db_and_tables, engine
from app.models import EmbeddingRecord, Service
from app.services.embedding import get_embedding_backend
from app.services.vector_store import get_vector_store


def seed_database(csv_path: str = "data/services.csv") -> None:
    path = Path(csv_path)
    if not path.exists():
        print(f"Error: {csv_path} does not exist. Run scripts/generate_dummy_data.py first.")
        sys.exit(1)

    create_db_and_tables()
    settings = get_settings()
    backend = get_embedding_backend()

    inserted = 0
    skipped = 0

    with open(path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        with Session(engine) as session:
            for row in reader:
                code = row["code"].strip()
                existing = session.exec(select(Service).where(Service.code == code)).first()
                if existing:
                    skipped += 1
                    continue

                service = Service(
                    code=code,
                    name=row["name"].strip(),
                    category=row["category"].strip(),
                    description=row["description"].strip(),
                    provider_name=row["provider_name"].strip(),
                    city=row["city"].strip(),
                    remote_available=str(row["remote_available"]).strip().lower() in ("true", "1", "yes"),
                    price_type=row["price_type"].strip().lower(),
                    price=float(row["price"]),
                    min_duration_hours=float(row["min_duration_hours"]),
                    max_duration_hours=float(row["max_duration_hours"]),
                    available=str(row["available"]).strip().lower() in ("true", "1", "yes"),
                    available_days=row["available_days"].strip(),
                    rating=float(row["rating"]),
                )
                session.add(service)
                session.commit()
                session.refresh(service)

                # Generate embedding
                embed_text = f"{service.name}. {service.category}. {service.description}"
                vec = backend.embed([embed_text])[0]

                emb_record = EmbeddingRecord(
                    record_id=service.id,
                    record_type="service",
                    vector=vec.tobytes(),
                    model_version=getattr(backend, "model_name", "dummy"),
                )
                session.add(emb_record)
                session.commit()
                inserted += 1

            # Refresh vector store
            vector_store = get_vector_store()
            vector_store.load_from_db(session)

    print(f"Seeding completed: {inserted} services inserted, {skipped} services skipped. Vector store count: {vector_store.count()}")


if __name__ == "__main__":
    seed_database()
