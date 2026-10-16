"""SQLModel database engine, session, and table creation."""
from __future__ import annotations

from sqlalchemy import inspect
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


def create_db_and_tables(target_engine=engine) -> None:
    """Create tables and apply safe additive fixes for older dev SQLite files.

    ``create_all`` creates new tables but deliberately does not alter existing
    ones. Older development databases therefore need the specs column added
    before ORM queries select the current Service model.
    """
    SQLModel.metadata.create_all(target_engine)
    if target_engine.dialect.name == "sqlite":
        columns = {column["name"] for column in inspect(target_engine).get_columns("services")}
        if "specs" not in columns:
            with target_engine.begin() as connection:
                connection.exec_driver_sql(
                    "ALTER TABLE services ADD COLUMN specs JSON NOT NULL DEFAULT '{}'"
                )


def get_session():
    """FastAPI dependency that yields a DB session per request."""
    with Session(engine) as session:
        yield session
