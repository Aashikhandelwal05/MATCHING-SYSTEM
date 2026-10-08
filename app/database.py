"""SQLModel database engine, session, and table creation."""
from __future__ import annotations

from sqlmodel import SQLModel, create_engine, Session
from app.config import settings

# Use check_same_thread=False for SQLite (single-process, single-worker app).
# For Postgres the connect_args are ignored.
connect_args: dict = {}
if settings.database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    # Uncomment for debugging: echo=True
)


def create_db_and_tables() -> None:
    """Create all tables defined in models.py (safe to call multiple times)."""
    SQLModel.metadata.create_all(engine)


def get_session():
    """FastAPI dependency that yields a DB session per request."""
    with Session(engine) as session:
        yield session
