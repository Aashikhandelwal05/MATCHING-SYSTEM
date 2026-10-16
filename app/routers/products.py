"""Product record creation and bulk import (matching uses /api/v1/match)."""
from __future__ import annotations

import csv
import io
import json

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlmodel import Session, select

from app.database import get_session
from app.product_models import Product
from app.product_schemas import ProductBulkResponse, ProductCreate, ProductRead
from app.security import require_api_key
from app.services.ingestion_service import ingest_product

router = APIRouter(prefix="/products", tags=["products"], dependencies=[Depends(require_api_key)])


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(body: ProductCreate, request: Request, session: Session = Depends(get_session)) -> ProductRead:
    if session.exec(select(Product).where(Product.code == body.code)).first():
        raise HTTPException(status_code=409, detail=f"Product with code '{body.code}' already exists.")
    return ProductRead.model_validate(ingest_product(body, session, request.app.state.vector_store,
                                                     request.app.state.embedding_backend))


@router.post("/bulk", response_model=ProductBulkResponse)
def bulk_products(request: Request, file: UploadFile = File(...), session: Session = Depends(get_session)) -> ProductBulkResponse:
    raw = file.file.read()
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 5 MB limit.")
    try:
        if (file.filename or "").lower().endswith(".json"):
            rows = json.loads(raw.decode("utf-8"))
        else:
            rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        if not isinstance(rows, list):
            raise ValueError("Expected a list of product objects")
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"Could not parse product upload: {exc}") from exc
    inserted = skipped = 0
    errors = []
    for line, row in enumerate(rows, 1):
        if isinstance(row.get("specs"), str):
            try:
                row["specs"] = json.loads(row["specs"] or "{}")
            except json.JSONDecodeError:
                errors.append({"row": line, "reason": "specs must contain valid JSON"})
                continue
        try:
            body = ProductCreate.model_validate(row)
            if session.exec(select(Product).where(Product.code == body.code)).first():
                skipped += 1
                continue
            ingest_product(body, session, request.app.state.vector_store, request.app.state.embedding_backend)
            inserted += 1
        except Exception as exc:
            session.rollback()
            errors.append({"row": line, "reason": str(exc)})
    return ProductBulkResponse(inserted=inserted, skipped=skipped, errors=errors)
