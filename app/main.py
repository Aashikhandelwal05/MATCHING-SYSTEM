"""FastAPI application entry point.

Responsibilities:
  - Lifespan: load embedding model once at startup, populate the vector store.
  - Register all routers under /api/v1.
  - Add global exception handlers so errors are always JSON (no tracebacks).
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

import numpy as np
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlmodel import Session, select

from app.config import settings
from app.database import create_db_and_tables, engine
from app.models import Embedding, Service
from app.routers import admin, feedback, health, match, records
from app.services.embedding import get_backend
from app.services.vector_store import VectorStore

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan: startup → yield → shutdown."""
    # 1. Create DB tables
    create_db_and_tables()

    # 2. Load embedding backend (downloads model on first run if needed)
    backend = get_backend(settings.embedding_backend, settings.embedding_model)
    app.state.embedding_backend = backend
    logger.info("Embedding backend loaded: %s", type(backend).__name__)

    # 3. Populate in-memory vector store from DB
    store = VectorStore()
    with Session(engine) as session:
        services = session.exec(select(Service)).all()
        svc_ids: list[int] = []
        vecs: list[np.ndarray] = []
        for svc in services:
            emb = session.exec(
                select(Embedding).where(Embedding.service_id == svc.id)
            ).first()
            if emb is not None:
                vec = np.frombuffer(emb.vector, dtype=np.float32).copy()
                svc_ids.append(svc.id)
                vecs.append(vec)
        store.load(svc_ids, vecs)

    app.state.vector_store = store
    logger.info("Vector store loaded: %d services", len(store))

    yield  # ── application runs ──

    logger.info("Shutting down.")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Matching System – TechHertz Innovations Pvt. Ltd.",
        description="Service provider matching API",
        version="1.0.0",
        lifespan=lifespan,
    )

    # ── Global exception handlers (never expose tracebacks) ────────────────
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled error: %s", exc, exc_info=True)
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})

    # ── Routers ────────────────────────────────────────────────────────────
    PREFIX = "/api/v1"
    app.include_router(health.router)            # /health (no prefix, no key)
    app.include_router(records.router, prefix=PREFIX)
    app.include_router(match.router, prefix=PREFIX)
    app.include_router(feedback.router, prefix=PREFIX)
    app.include_router(admin.router, prefix=PREFIX)

    return app


app = create_app()
