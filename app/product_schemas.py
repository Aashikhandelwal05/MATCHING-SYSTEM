"""Product record schemas; product inventory and service fields are excluded."""
from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field, ConfigDict


class ProductCreate(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=180)
    brand: str = Field(default="", max_length=100)
    category: str = Field(min_length=1, max_length=80)
    price: float = Field(gt=0)
    specs: dict[str, Any] = Field(default_factory=dict)
    description: str = Field(default="", max_length=2000)


class ProductRead(ProductCreate):
    id: int
    item_type: str = "product"
    model_config = ConfigDict(from_attributes=True)


class ProductBulkResponse(BaseModel):
    inserted: int
    skipped: int
    errors: list[dict[str, Any]]
