"""Pydantic v2 request/response schemas (separate from SQLModel tables)."""
from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Service schemas
# ---------------------------------------------------------------------------

class ServiceCreate(BaseModel):
    code: str
    name: str
    category: str
    description: str = ""
    provider_name: str
    city: str
    remote_available: bool = False
    price_type: str
    price: float
    min_duration_hours: float
    max_duration_hours: float
    available: bool = True
    available_days: str = "Mon-Fri"
    rating: float = Field(0.0, ge=0.0, le=5.0)

    @field_validator("price_type")
    @classmethod
    def validate_price_type(cls, v: str) -> str:
        if v not in ("hourly", "fixed"):
            raise ValueError("price_type must be 'hourly' or 'fixed'")
        return v

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: float) -> float:
        if not (0.0 <= v <= 5.0):
            raise ValueError("rating must be between 0 and 5")
        return v


class ServiceRead(BaseModel):
    id: int
    code: str
    name: str
    category: str
    description: str
    provider_name: str
    city: str
    remote_available: bool
    price_type: str
    price: float
    min_duration_hours: float
    max_duration_hours: float
    available: bool
    available_days: str
    rating: float

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Bulk upload
# ---------------------------------------------------------------------------

class BulkUploadError(BaseModel):
    row: int
    reason: str


class BulkUploadResponse(BaseModel):
    inserted: int
    skipped: int
    errors: list[BulkUploadError]


# ---------------------------------------------------------------------------
# Match request / response
# ---------------------------------------------------------------------------

class MatchRequest(BaseModel):
    service_needed: str = Field(..., min_length=1)
    city: str = Field(..., min_length=1)
    duration_hours: float = Field(..., gt=0)
    budget: float = Field(..., gt=0)
    customer_ref: Optional[str] = None
    timeline: Optional[str] = None
    notes: Optional[str] = None
    limit: Optional[int] = Field(None, ge=1, le=100)
    include_ineligible: bool = False


class MatchResultItem(BaseModel):
    match_id: int
    rank: int
    service_id: int
    code: str
    name: str
    category: str
    provider_name: str
    city: str
    total_cost: float
    score: float
    similarity: float
    reasons: list[str]
    eligible: bool
    violations: list[str]


class MatchResponse(BaseModel):
    request_id: int
    count: int
    message: str
    results: list[MatchResultItem]


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

class FeedbackCreate(BaseModel):
    match_id: int
    action: str

    @field_validator("action")
    @classmethod
    def validate_action(cls, v: str) -> str:
        if v not in ("click", "save", "accept", "reject"):
            raise ValueError("action must be one of: click, save, accept, reject")
        return v


class FeedbackRead(BaseModel):
    id: int
    match_id: int
    action: str

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Admin / Override
# ---------------------------------------------------------------------------

class OverrideCreate(BaseModel):
    service_id: int
    action: str

    @field_validator("action")
    @classmethod
    def validate_action(cls, v: str) -> str:
        if v not in ("pin", "hide"):
            raise ValueError("action must be 'pin' or 'hide'")
        return v


class OverrideRead(BaseModel):
    id: int
    service_id: int
    action: str

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    status: str
    services_loaded: int
    embedding_backend: str
