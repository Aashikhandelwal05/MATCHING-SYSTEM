"""Admin endpoints: create and remove service overrides (pin / hide)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlmodel import Session, select

from app.database import get_session
from app.models import Override, Service
from app.schemas import OverrideCreate, OverrideRead
from app.security import require_api_key

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_api_key)])


@router.post("/override", response_model=OverrideRead, status_code=status.HTTP_201_CREATED)
async def create_override(body: OverrideCreate, session: Session = Depends(get_session)) -> OverrideRead:
    """Pin or hide a service.  Replaces any existing override for that service."""
    svc = session.get(Service, body.service_id)
    if svc is None:
        raise HTTPException(status_code=404, detail=f"Service {body.service_id} not found.")

    # Remove existing override for this service if any
    existing = session.exec(select(Override).where(Override.service_id == body.service_id)).all()
    for ov in existing:
        session.delete(ov)

    override = Override(service_id=body.service_id, action=body.action)
    session.add(override)
    session.commit()
    session.refresh(override)
    return OverrideRead.model_validate(override)


@router.delete("/override/{service_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def delete_override(service_id: int, session: Session = Depends(get_session)) -> Response:
    """Remove the active override for a service."""
    overrides = session.exec(select(Override).where(Override.service_id == service_id)).all()
    if not overrides:
        raise HTTPException(status_code=404, detail=f"No override found for service {service_id}.")
    for ov in overrides:
        session.delete(ov)
    session.commit()
    return Response(status_code=204)
