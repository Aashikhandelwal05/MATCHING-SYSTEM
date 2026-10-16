"""Product-only persistence model, kept separate from service listings."""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import Column, JSON, Text
from sqlmodel import Field, SQLModel


class Product(SQLModel, table=True):
    __tablename__ = "products"

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True, max_length=40)
    name: str = Field(max_length=180)
    brand: str = Field(max_length=100)
    category: str = Field(max_length=40, index=True)
    price: float
    specs: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False, default=dict))
    description: str = Field(default="", sa_column=Column(Text, nullable=False, default=""))
