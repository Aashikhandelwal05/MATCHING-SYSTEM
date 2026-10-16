"""Services CRUD and bulk-upload endpoints."""
from __future__ import annotations

import csv
import io
import json
import logging
from typing import Annotated

from fastapi import APIRouter, Body, Depends, File, HTTPException, Request, Response, UploadFile, status
from sqlmodel import Session, select

from app.database import get_session
from app.models import Service
from app.product_models import Product
from app.product_schemas import ProductCreate, ProductRead
from app.schemas import BulkUploadError, BulkUploadResponse, ServiceCreate, ServiceRead
from app.security import require_api_key
from app.services.ingestion_service import ingest_product, ingest_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/records", tags=["records"], dependencies=[Depends(require_api_key)])

_MAX_BYTES = 5 * 1024 * 1024   # 5 MB
_MAX_ROWS = 1000


@router.post("", response_model=ServiceRead | ProductRead, status_code=status.HTTP_201_CREATED)
def create_record(request: Request, body: dict = Body(...), session: Session = Depends(get_session)):
    """Create a service or product in the corresponding separate table.

    Product-shaped payloads are accepted on the same records endpoint. Sending
    ``item_type: product`` is explicit; a product payload with ``brand``/``specs``
    and no service-only fields is also recognized for compatibility.
    """
    is_product = body.get("item_type") == "product" or (
        "provider_name" not in body and "city" not in body
        and ("brand" in body or "specs" in body)
    )
    if is_product:
        try:
            product_body = ProductCreate.model_validate(body)
        except Exception as exc:
            raise HTTPException(status_code=422, detail=exc.errors() if hasattr(exc, "errors") else str(exc)) from exc
        if session.exec(select(Product).where(Product.code == product_body.code)).first() or session.exec(
            select(Service).where(Service.code == product_body.code)
        ).first():
            raise HTTPException(status_code=409, detail=f"Record with code '{product_body.code}' already exists.")
        product = ingest_product(product_body, session, request.app.state.vector_store, request.app.state.embedding_backend)
        return ProductRead.model_validate(product)

    try:
        service_body = ServiceCreate.model_validate(body)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=exc.errors() if hasattr(exc, "errors") else str(exc)) from exc
    if session.exec(select(Service).where(Service.code == service_body.code)).first() or session.exec(
        select(Product).where(Product.code == service_body.code)
    ).first():
        raise HTTPException(status_code=409, detail=f"Record with code '{service_body.code}' already exists.")
    svc = ingest_service(service_body, session, request.app.state.vector_store, request.app.state.embedding_backend)
    return ServiceRead.model_validate(svc)


@router.post("/bulk", response_model=BulkUploadResponse)
def bulk_upload(request: Request, file: UploadFile = File(...), session: Session = Depends(get_session)) -> BulkUploadResponse:
    """Upload a CSV or JSON file of services (max 5 MB, max 1000 rows)."""
    raw = file.file.read()
    if len(raw) > _MAX_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 5 MB limit.")

    filename = (file.filename or "").lower()
    rows: list[dict] = []

    try:
        if filename.endswith(".json"):
            rows = json.loads(raw.decode("utf-8"))
            if not isinstance(rows, list):
                raise HTTPException(status_code=422, detail="JSON file must contain a list of objects.")
        else:
            # Reject files with null bytes or non-printable control chars (binary garbage)
            if b"\x00" in raw or any(b < 0x09 for b in raw):
                raise HTTPException(status_code=422, detail="File appears to be binary or corrupt; expected UTF-8 CSV.")
            # treat as CSV by default
            text = raw.decode("utf-8")
            reader = csv.DictReader(io.StringIO(text))
            rows = [dict(r) for r in reader]
            if not rows and not any(c.isalpha() for c in text):
                raise HTTPException(status_code=422, detail="File appears to be binary or corrupt; expected UTF-8 CSV.")
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=422, detail=f"Could not parse file: {exc}") from exc

    if len(rows) > _MAX_ROWS:
        raise HTTPException(status_code=422, detail=f"File contains {len(rows)} rows; maximum is {_MAX_ROWS}.")

    inserted = 0
    skipped = 0
    errors: list[BulkUploadError] = []

    for idx, row in enumerate(rows, start=1):
        # coerce booleans that come as strings from CSV
        for bool_field in ("remote_available", "available"):
            if bool_field in row and isinstance(row[bool_field], str):
                row[bool_field] = row[bool_field].strip().lower() in ("true", "1", "yes")
        for float_field in ("price", "min_duration_hours", "max_duration_hours", "rating"):
            if float_field in row and row[float_field] != "":
                try:
                    row[float_field] = float(row[float_field])
                except (ValueError, TypeError):
                    pass  # let pydantic catch this
        if "stock" in row and row["stock"] != "":
            try:
                row["stock"] = int(row["stock"])
            except (ValueError, TypeError):
                pass
        elif "stock" in row:
            row["stock"] = None

        is_product = row.get("item_type") == "product"
        try:
            if is_product:
                if isinstance(row.get("specs"), str):
                    row["specs"] = json.loads(row["specs"] or "{}")
                item = ProductCreate.model_validate(row)
                duplicate = session.exec(select(Product).where(Product.code == item.code)).first() or session.exec(
                    select(Service).where(Service.code == item.code)
                ).first()
            else:
                item = ServiceCreate.model_validate(row)
                duplicate = session.exec(select(Service).where(Service.code == item.code)).first() or session.exec(
                    select(Product).where(Product.code == item.code)
                ).first()
            if duplicate:
                skipped += 1
                continue
            if is_product:
                ingest_product(item, session, request.app.state.vector_store, request.app.state.embedding_backend)
            else:
                ingest_service(item, session, request.app.state.vector_store, request.app.state.embedding_backend)
            inserted += 1
        except Exception as exc:
            errors.append(BulkUploadError(row=idx, reason=str(exc)))

    return BulkUploadResponse(inserted=inserted, skipped=skipped, errors=errors)


@router.get("/{service_id}", response_model=ServiceRead)
def get_service(service_id: int, session: Session = Depends(get_session)) -> ServiceRead:
    """Retrieve a single service by ID."""
    svc = session.get(Service, service_id)
    if svc is None:
        raise HTTPException(status_code=404, detail=f"Service {service_id} not found.")
    return ServiceRead.model_validate(svc)


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_service(service_id: int, request: Request, session: Session = Depends(get_session)) -> Response:
    """Delete a service and remove it from the in-memory vector store."""
    from app.models import Embedding
    svc = session.get(Service, service_id)
    if svc is None:
        raise HTTPException(status_code=404, detail=f"Service {service_id} not found.")

    # Remove from vector store first
    request.app.state.vector_store.remove(service_id)

    # Delete embeddings
    embs = session.exec(select(Embedding).where(Embedding.service_id == service_id)).all()
    for e in embs:
        session.delete(e)

    session.delete(svc)
    session.commit()
    return Response(status_code=204)
