"""Pydantic v2 request/response schemas (separate from SQLModel tables)."""
from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field, field_validator, model_validator
from app.services.spec_service import normalize_requested_specs


# ---------------------------------------------------------------------------
# Service schemas
# ---------------------------------------------------------------------------

class ServiceCreate(BaseModel):
    code: str = Field(..., max_length=50)
    name: str = Field(..., max_length=150)
    category: str = Field(..., max_length=80)
    description: str = Field("", max_length=2000)
    provider_name: str = Field(..., max_length=150)
    city: str = Field(..., max_length=80)
    remote_available: bool = False
    item_type: str = "service"
    stock: Optional[int] = None
    specs: dict[str, Any] = Field(default_factory=dict)
    price_type: str
    price: float = Field(..., gt=0)
    min_duration_hours: Optional[float] = Field(None, gt=0)
    max_duration_hours: Optional[float] = Field(None, gt=0)
    available: bool = True
    available_days: str = "Mon-Fri"
    rating: float = Field(0.0, ge=0.0, le=5.0)

    @field_validator("code", "name", "category", "description", "provider_name", "city", "price_type", "available_days", mode="before")
    @classmethod
    def strip_text_fields(cls, v: object) -> object:
        return v.strip() if isinstance(v, str) else v

    @field_validator("item_type")
    @classmethod
    def validate_item_type(cls, v: str) -> str:
        if v not in ("service", "product"):
            raise ValueError("item_type must be 'service' or 'product'")
        return v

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

    @model_validator(mode="after")
    def validate_listing_rules(self) -> "ServiceCreate":
        if self.item_type == "product":
            if self.price_type != "fixed":
                raise ValueError("products must use price_type 'fixed'")
            if self.stock is None or self.stock < 0:
                raise ValueError("products require stock greater than or equal to 0")
            if self.min_duration_hours is not None or self.max_duration_hours is not None:
                raise ValueError("products must not have duration hours")
            return self
        if self.min_duration_hours is None or self.max_duration_hours is None:
            raise ValueError("services require min_duration_hours and max_duration_hours")
        if self.max_duration_hours < self.min_duration_hours:
            raise ValueError("max_duration_hours must be greater than or equal to min_duration_hours")
        return self


class ServiceRead(BaseModel):
    id: int
    code: str
    name: str
    category: str
    description: str
    provider_name: str
    city: str
    remote_available: bool
    item_type: str
    stock: Optional[int]
    specs: dict[str, Any] = Field(default_factory=dict)
    price_type: str
    price: float
    min_duration_hours: Optional[float]
    max_duration_hours: Optional[float]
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
    service_needed: str = Field(..., min_length=1, max_length=500)
    city: Optional[str] = Field(None, min_length=1, max_length=80)
    duration_hours: Optional[float] = Field(None, gt=0)
    budget: Optional[float] = Field(None, gt=0)
    max_price: Optional[float] = Field(None, gt=0)
    item_type: str = "any"
    customer_ref: Optional[str] = Field(None, max_length=100)
    timeline: Optional[str] = None
    notes: Optional[str] = Field(None, max_length=1000)
    limit: int = Field(10, ge=1, le=50)
    include_ineligible: bool = False
    specs: Optional[dict[str, Any]] = None
    required_specs: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_spec_fields(self) -> "MatchRequest":
        try:
            normalize_requested_specs(self.specs, self.required_specs, self.service_needed + " " + (self.notes or ""))
        except ValueError as exc:
            raise ValueError(str(exc)) from exc
        return self

    @field_validator("service_needed", "city", "customer_ref", "timeline", "notes", mode="before")
    @classmethod
    def strip_text_fields(cls, v: object) -> object:
        return v.strip() if isinstance(v, str) else v

    @field_validator("item_type")
    @classmethod
    def validate_request_item_type(cls, v: str) -> str:
        if v not in ("service", "product", "any"):
            raise ValueError("item_type must be 'service', 'product', or 'any'")
        return v


class MatchResultItem(BaseModel):
    match_id: int
    rank: int
    service_id: int
    code: str
    name: str
    category: str
    item_type: str
    provider_name: str
    city: str
    total_cost: float
    score: float
    similarity: float
    reasons: list[str]
    eligible: bool
    violations: list[str]
    specs: dict[str, Any] = Field(default_factory=dict)
    spec_matches: list[dict[str, Any]] = Field(default_factory=list)
    parsed_specs: dict[str, Any] = Field(default_factory=dict)
    semantic_score: Optional[float] = None
    filter_or_spec_score: Optional[float] = None
    final_score: Optional[float] = None
    match_tier: Optional[str] = None
    explanation: Optional[str] = None


class MatchResponse(BaseModel):
    request_id: int
    count: int
    returned: int
    message: str
    results: list[dict[str, Any]]


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

class FeedbackCreate(BaseModel):
    match_id: int
    action: str

    @field_validator("action", mode="before")
    @classmethod
    def strip_text_fields(cls, v: object) -> object:
        return v.strip() if isinstance(v, str) else v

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

    @field_validator("action", mode="before")
    @classmethod
    def strip_text_fields(cls, v: object) -> object:
        return v.strip() if isinstance(v, str) else v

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
    embedding_model: str
