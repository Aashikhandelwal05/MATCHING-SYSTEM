"""SQLModel ORM table definitions.

Uses SQLAlchemy JSON and LargeBinary column types so the schema works on
both SQLite (development) and Postgres (production) without changes.

Note: Back-populate relationships are intentionally omitted for compatibility
with SQLModel 0.0.48. Related records are accessed via explicit FK queries.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Column, JSON, LargeBinary, Text
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------

class Service(SQLModel, table=True):
    __tablename__ = "services"

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True, max_length=20)
    name: str
    category: str
    description: str = Field(default="", sa_column=Column(Text, nullable=False, default=""))
    provider_name: str
    city: str
    remote_available: bool = Field(default=False)
    item_type: str = Field(default="service")  # service | product
    stock: Optional[int] = Field(default=None)
    specs: Any = Field(default_factory=dict, sa_column=Column(JSON, nullable=False, default=dict))
    price_type: str  # "hourly" | "fixed"
    price: float
    min_duration_hours: Optional[float] = Field(default=None)
    max_duration_hours: Optional[float] = Field(default=None)
    available: bool = Field(default=True)
    available_days: str = Field(default="Mon-Fri")
    rating: float = Field(default=0.0)
    created_at: datetime = Field(default_factory=_now)


# ---------------------------------------------------------------------------
# CustomerRequest
# ---------------------------------------------------------------------------

class CustomerRequest(SQLModel, table=True):
    __tablename__ = "customer_requests"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_ref: Optional[str] = Field(default=None)
    service_needed: str = Field(sa_column=Column(Text, nullable=False))
    city: str
    duration_hours: Optional[float] = Field(default=None)
    budget: float
    timeline: Optional[str] = Field(default=None)
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: datetime = Field(default_factory=_now)


# ---------------------------------------------------------------------------
# Embedding
# ---------------------------------------------------------------------------

class Embedding(SQLModel, table=True):
    __tablename__ = "embeddings"

    id: Optional[int] = Field(default=None, primary_key=True)
    record_id: int = Field(index=True)
    record_type: str = Field(default="service")
    vector: bytes = Field(sa_column=Column(LargeBinary, nullable=False))
    model_version: str
    created_at: datetime = Field(default_factory=_now)

    # FK to services
    service_id: Optional[int] = Field(default=None, foreign_key="services.id")


# ---------------------------------------------------------------------------
# MatchResult
# ---------------------------------------------------------------------------

class MatchResult(SQLModel, table=True):
    __tablename__ = "match_results"

    id: Optional[int] = Field(default=None, primary_key=True)
    request_id: int = Field(foreign_key="customer_requests.id", index=True)
    service_id: int = Field(foreign_key="services.id", index=True)
    score: float
    similarity: float
    rank: int
    reasons: Any = Field(default=None, sa_column=Column(JSON))
    eligible: bool = Field(default=True)
    violations: Any = Field(default=None, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_now)


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

class Feedback(SQLModel, table=True):
    __tablename__ = "feedback"

    id: Optional[int] = Field(default=None, primary_key=True)
    match_id: int = Field(foreign_key="match_results.id", index=True)
    action: str  # click | save | accept | reject
    created_at: datetime = Field(default_factory=_now)


# ---------------------------------------------------------------------------
# Override
# ---------------------------------------------------------------------------

class Override(SQLModel, table=True):
    __tablename__ = "overrides"

    id: Optional[int] = Field(default=None, primary_key=True)
    service_id: int = Field(foreign_key="services.id", index=True)
    action: str  # "pin" | "hide"
    created_at: datetime = Field(default_factory=_now)
