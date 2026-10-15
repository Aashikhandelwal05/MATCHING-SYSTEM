"""Health check endpoint (no API key required)."""
from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas import HealthResponse
from app.config import settings

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
@router.get("/api/v1/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    """Returns service status and number of loaded service embeddings."""
    store = request.app.state.vector_store
    backend = request.app.state.embedding_backend
    return HealthResponse(
        status="ok",
        services_loaded=len(store.service_ids),
        embedding_backend=type(backend).__name__,
        embedding_model=settings.embedding_model,
    )
