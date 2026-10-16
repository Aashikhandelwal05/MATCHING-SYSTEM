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

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlmodel import Session, select

from app.config import settings
from app.database import create_db_and_tables, engine
from app.models import Service
from app.product_models import Product
from app.routers import admin, feedback, health, match, products, records
from app.services.embedding import get_backend
from app.services.category_service import CategoryIndex
from app.services.embedding_check import load_versioned_embeddings
from app.services.vector_store import VectorStore
from app.services.product_matching import _product_text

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
        services = session.exec(select(Service).where(Service.item_type == "service")).all()
        products = session.exec(select(Product)).all()
        load_versioned_embeddings(services, session, store, backend, settings.embedding_model)
        product_vectors = backend.embed([_product_text(product) for product in products]) if products else []
        store.load_product_index([product.id for product in products], product_vectors)
        # Re-embedding commits expire ORM objects; build prototypes before the
        # session closes so category construction never touches detached rows.
        category_index = CategoryIndex.build(services, backend, products)

    app.state.vector_store = store
    logger.info("Vector store loaded: %d services and %d products", len(store.service_ids), len(store.product_ids))
    app.state.category_index = category_index
    logger.info("Category prototypes loaded: %d", len(app.state.category_index.prototypes))

    yield  # ── application runs ──

    logger.info("Shutting down.")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Matching System",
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
    app.include_router(products.router, prefix=PREFIX)
    app.include_router(feedback.router, prefix=PREFIX)
    app.include_router(admin.router, prefix=PREFIX)

    return app


app = create_app()
