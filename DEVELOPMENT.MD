# Matching System — Developer Reference

---

## 1. Project Overview

The **Matching System** is a REST API built with **FastAPI** that intelligently matches a natural-language user query to the most relevant **services** or **products** in a catalogue.

It combines semantic embedding search (via a pretrained sentence-transformer model) with hard business filters, weighted ranking, and human-readable explanations. A single `/match` endpoint handles services, products, or both, routing the query automatically based on its content.

The system is designed to be:

- **Offline-capable for tests** — a dummy embedding backend means the full test suite runs without downloading any model.
- **Easy to swap databases** — SQLite for development; switch to PostgreSQL by changing one env variable.
- **Self-contained** — no external vector database required; all vectors are held in memory and searched with dot-product ANN.

---

## 2. Functionality

### 2.1 Core Match Pipeline

The `/api/v1/match` endpoint accepts a plain-text query and optional filters, then returns a ranked list of results with scores and reasons.

| Feature | Description |
|---|---|
| **Semantic search** | Query is embedded with `all-MiniLM-L6-v2` and compared against stored item vectors |
| **Category routing** | Prototype vectors decide automatically whether the query is about a service, a product, or both (`item_type: any`) |
| **Hard filters** | Services are pre-filtered by city/remote, budget, duration, availability, and hidden status before ranking |
| **Weighted ranking** | Final score = similarity × 0.6 + rating × 0.2 + price-fit × 0.1 + recency × 0.1 + pinned bonus |
| **Spec scoring** | For products, the query is parsed for explicit features (RAM, storage, processor, 5G, camera) and each product is scored by feature overlap |
| **Explanations** | Every result includes a human-readable `reason` string describing why it was matched |
| **No-result fallback** | When zero results pass filters, the API returns suggestions and a reason string instead of an empty list |

### 2.2 Service Management

| Endpoint | Method | Description |
|---|---|---|
| `/api/v1/records` | POST | Add a single service |
| `/api/v1/records/{id}` | GET | Retrieve a service by ID |
| `/api/v1/records/{id}` | DELETE | Remove a service |
| `/api/v1/records/bulk` | POST | Bulk upload services from JSON or CSV |
| `/api/v1/products` | POST | Add a single product |
| `/api/v1/products/bulk` | POST | Bulk upload products from JSON or CSV |

### 2.3 Feedback & Admin

| Endpoint | Method | Description |
|---|---|---|
| `/api/v1/feedback` | POST | Store user feedback on a match result |
| `/api/v1/admin/override` | POST | Pin or hide a service |
| `/api/v1/admin/override/{id}` | DELETE | Remove a pin/hide override |

### 2.4 Data Model

**Services** — name, category, city/remote flag, price, duration, availability, rating, embedding vector, hidden flag, pin/boost override.

**Products** — name, brand, category, price, specs (RAM, storage, processor, connectivity, camera), description, embedding vector.

---

## 3. Architecture

### 3.1 API Layer

```
Client (Swagger / HTTP)
        │
        ▼
┌────────────────────────────────────────────┐
│              FastAPI Application            │
│                  app/main.py                │
│  • Lifespan: load model, build vector store │
│  • Register routers under /api/v1           │
│  • Global exception handler (no tracebacks) │
└────────────┬───────────────────────────────┘
             │
     ┌───────▼────────┐
     │  X-API-Key Auth │  app/security.py
     │  (all except    │  — 401 if missing or wrong
     │   /health)      │
     └───────┬────────┘
             │
    ┌────────▼──────────────────────────────────────┐
    │                   Routers                      │
    │                                                │
    │  GET    /health                  → health.py   │
    │  POST   /api/v1/match            → match.py    │
    │  POST   /api/v1/records          → records.py  │
    │  GET    /api/v1/records/{id}     → records.py  │
    │  DELETE /api/v1/records/{id}     → records.py  │
    │  POST   /api/v1/records/bulk     → records.py  │
    │  POST   /api/v1/products         → records.py  │
    │  POST   /api/v1/products/bulk    → records.py  │
    │  POST   /api/v1/feedback         → feedback.py │
    │  POST   /api/v1/admin/override   → admin.py    │
    │  DELETE /api/v1/admin/override/{id} → admin.py │
    └────────┬──────────────────────────────────────┘
```

### 3.2 Match Pipeline

```
    ┌────────▼────────────────────────────────────────────┐
    │                  Match Pipeline                      │
    │                                                      │
    │  1. Category Routing       (category_service.py)     │
    │     • Embed the query                                │
    │     • Compare to service & product prototype vectors │
    │     • Route to:  service | product | both            │
    │                                                      │
    │  ── SERVICE PATH ────────────────────────────────    │
    │  2. Hard Filters           (filter_service.py)       │
    │     city / remote · budget · duration · available    │
    │     hidden services removed                          │
    │                                                      │
    │  3. ANN Retrieval          (retrieval_reranking.py)  │
    │     Dot-product search on in-memory service vectors  │
    │                                                      │
    │  4. Weighted Ranking       (ranking_service.py)      │
    │     similarity × 0.6 + rating × 0.2                 │
    │     + price_fit × 0.1 + recency × 0.1               │
    │     + pinned bonus                                   │
    │                                                      │
    │  5. Explanation            (explanation_service.py)  │
    │     Human-readable reason per result                 │
    │                                                      │
    │  ── PRODUCT PATH ────────────────────────────────    │
    │  2. ANN Retrieval          (product_matching.py)     │
    │     Dot-product search on in-memory product vectors  │
    │                                                      │
    │  3. Spec Scoring           (spec_service.py)         │
    │     Parse query features (RAM, storage, processor…)  │
    │     Score each product by feature overlap            │
    │     required_specs → hard filter                     │
    │                                                      │
    │  4. Final Ranking          (product_matching.py)     │
    │     similarity + spec_score + budget_fit             │
    │                                                      │
    │  5. Explanation            (explanation_service.py)  │
    │     Matched / missing features per result            │
    └────────┬────────────────────────────────────────────┘
             │
    ┌────────▼──────────────────┐
    │     No-Result Fallback     │  no_result_service.py
    │  If 0 results pass filters │  — returns suggestions
    │                            │    + reason why no match
    └────────┬──────────────────┘
             │
    ┌────────▼──────────────────────────┐
    │          JSON Response             │
    │  count · returned · items          │
    │  Each item includes:               │
    │  • id, name, category, score       │
    │  • reason (human-readable)         │
    │  • item_type  (service / product)  │
    └───────────────────────────────────┘
```

### 3.3 Storage Layer

| Component | Technology | Notes |
|---|---|---|
| **Relational DB** | SQLite (dev) / PostgreSQL (prod) | Managed via SQLModel ORM; URL set in `.env` |
| **Vector store** | In-memory (Python lists + NumPy) | Rebuilt from DB on startup; separate indexes for services and products |
| **Embedding model** | `all-MiniLM-L6-v2` (SentenceTransformers) | Swappable; dummy backend used during tests |

---

## 4. Key Design Decisions

| Decision | Reason |
|---|---|
| **In-memory vector store** | No external vector DB needed; fast dot-product search on CPU |
| **Single `/match` endpoint** | One API for services, products, or auto-detect (`item_type: any`) |
| **`all-MiniLM-L6-v2` model** | Small, fast, good semantic quality for short queries |
| **Dummy backend for tests** | All tests run offline without downloading the model |
| **SQLite for dev** | Zero setup; swap to PostgreSQL via `DATABASE_URL` in `.env` |
| **Hard filters before ranking** | Eliminates impossible results before scoring to keep ranking clean |
| **Category prototype vectors** | Lets `item_type: any` route intelligently without keyword rules |
| **Minimum similarity threshold (0.30)** | Removes weak word-overlap matches that are not semantically relevant |

---

## 5. Project Structure

```
Matching System/
│
├── app/                                    # Core FastAPI application
│   ├── main.py                             # App entry point: lifespan, routers, exception handlers
│   ├── config.py                           # Settings loaded from .env (API key, DB URL, model name)
│   ├── database.py                         # SQLite engine + create_db_and_tables()
│   ├── models.py                           # SQLModel ORM: Service table (services + overrides + feedback)
│   ├── product_models.py                   # SQLModel ORM: Product table
│   ├── schemas.py                          # Pydantic request/response schemas for services & match
│   ├── product_schemas.py                  # Pydantic request/response schemas for products
│   ├── security.py                         # API key validation dependency (X-API-Key header)
│   │
│   ├── routers/                            # FastAPI route handlers
│   │   ├── health.py                       # GET /health — unauthenticated health check
│   │   ├── records.py                      # CRUD for services: create, get, delete, bulk upload
│   │   ├── match.py                        # POST /api/v1/match — unified match for services & products
│   │   ├── feedback.py                     # POST /api/v1/feedback — store user feedback on results
│   │   └── admin.py                        # POST /api/v1/admin/override — pin or hide a service
│   │
│   └── services/                           # Business logic layer
│       ├── embedding.py                    # Embedding backend abstraction (SentenceTransformer / dummy)
│       ├── embedding_check.py              # Detects model version mismatch and re-embeds if needed
│       ├── vector_store.py                 # In-memory store: service + product ANN indexes
│       ├── category_service.py             # Category prototype vectors for routing (service vs product)
│       ├── ingestion_service.py            # Embeds and saves new services to DB + vector store
│       ├── filter_service.py               # Hard filters: city, budget, duration, availability, hidden
│       ├── retrieval_reranking.py          # ANN retrieval → rerank by cosine similarity
│       ├── ranking_service.py              # Weighted score: similarity + rating + price fit + recency
│       ├── matching_service.py             # Orchestrates service match pipeline end-to-end
│       ├── product_matching.py             # Full product match pipeline: embed → ANN → spec score → rank
│       ├── spec_service.py                 # Parses product specs from query; scores spec overlap
│       ├── explanation_service.py          # Builds human-readable reason strings for each result
│       ├── no_result_service.py            # Generates suggestions when no results pass filters
│       └── feedback_service.py             # Writes feedback rows to DB
│
├── scripts/                                # Developer utilities
│   ├── generate_dummy_data.py              # Generates services.json/csv (999) and products.json/csv (401)
│   ├── generate_product_data.py            # Standalone product data generator
│   ├── seed_db.py                          # Clears DB, inserts services + products, refreshes embeddings
│   ├── seed_products.py                    # Seeds only product data
│   └── demo.py                             # CLI demo: runs sample queries and prints ranked results
│
├── tests/                                  # Pytest test suite (all run offline with dummy backend)
│   ├── conftest.py                         # Shared fixtures: test app client, seeded DB
│   ├── test_api_match.py                   # Match endpoint: service, product, any, edge cases
│   ├── test_api_records.py                 # Service CRUD and bulk upload
│   ├── test_api_feedback_admin.py          # Feedback and admin override endpoints
│   ├── test_product_matching.py            # Product match pipeline unit tests
│   ├── test_product_support.py             # Product schema, ingestion and retrieval
│   ├── test_category_matching.py           # Category routing: service vs product detection
│   ├── test_unified_routing.py             # item_type=any routing logic
│   ├── test_filter_service.py              # Hard filter combinations
│   ├── test_ranking_service.py             # Ranking score calculation
│   ├── test_retrieval_reranking.py         # ANN retrieval + reranking
│   ├── test_spec_service.py                # Spec parsing and overlap scoring
│   ├── test_explanation_service.py         # Reason string generation
│   ├── test_ingestion_service.py           # Service embedding and ingestion
│   ├── test_embedding_check.py             # Model version mismatch re-embed
│   ├── test_no_result_service.py           # No-result fallback suggestions
│   ├── test_schema_validation.py           # Pydantic schema validation rules
│   ├── test_security_errors.py             # Missing/invalid API key responses
│   ├── test_demo_table.py                  # Demo script output structure
│   └── test_database_schema_upgrade.py     # DB migration safety check
│
├── eval/
│   └── evaluate.py                         # Offline evaluation: Precision@5 over test queries
│
├── data/                                   # Generated data files (not committed)
│   ├── services.json / services.csv        # 999 service records
│   └── products.json / products.csv        # 401 product records
│
├── matching_system.db                      # SQLite database (dev only)
├── .env                                    # Environment variables (API key, DB URL, model)
├── .env.example                            # Template for .env
├── requirements.txt                        # Python dependencies
├── Dockerfile                              # Production container build
├── docker-compose.yml                      # Docker Compose for local container run
├── pytest.ini                              # Pytest configuration
├── README.md                               # Project overview and quick-start guide
├── SWAGGER_GUIDE.md                        # Full Swagger UI usage guide with examples
├── run guide                               # Quick reference for running and testing the server
└── DEVELOPMENT.MD                          # This file: project reference and architecture guide
```

---

## 4. Development Log

### 08 Oct 2026 — Setup and core logic

- Set up the project (configuration, database, API key security) and created the database tables.
- Created sample data (60 services across 10 categories, with edge cases), 10 sample requests, 20 test queries and a seed script.
- Added the pretrained `all-MiniLM-L6-v2` embedding model (no training) and a dummy option for offline tests.
- Built the in-memory vector store, the filters (availability, city or remote, duration, budget, hidden services) and the weighted ranking with reasons.

---

### 09 Oct 2026 — APIs and tests

- Built the APIs: add, view and delete services, bulk upload (CSV and JSON), match, feedback and admin pin/hide.
- Added error handling (401, 404, 409 and 422) and one log line for every match request.
- Wrote automated tests that run offline. All tests passed.

---

### 12 Oct 2026 — Evaluation, Docker files, README and first push

- Built the evaluation script. The real-model run gave an average Precision@5 of 0.7688 on 16 queries, and 4 queries returned no results.
- Prepared the Dockerfile and docker-compose and wrote the README.
- Cleaned the repository and pushed the first version to GitHub.

---

### 13 Oct 2026 — Demo and matching quality fixes

- Showed the system to Tushar and discussed the next requirement: product data (laptops and mobiles) with the flow match, rank and recommend.
- Raised the minimum similarity from 0.20 to 0.30 to remove weak word-overlap matches.
- Improved the text used for embeddings and made the seed script refresh existing embeddings.
- Updated the test queries to use cities that have the service category.
- Fixed bulk CSV upload so a corrupt file returns a 422 error.
- Pushed the changes to GitHub.

---

### 14–15 Oct 2026 — More data and product matching

- Expanded the service data and added product data (laptops and mobiles) with features such as RAM, storage, processor, 5G and camera.
- Built product matching: the requirement text is turned into features, and products are ranked by how many requested features they meet. Each result shows matched and missing features, and the best product is recommended.
- Added 40 products and tests for product matching. All tests passed.

---

### 16 Oct 2026 — One system for services and products, cleanup and push

- Merged services and products into one system: one match API, one vector store, category-based routing.
- Removed city, availability, stock and duration fields from the product data. Products now have only name, brand, category, price, specs and description.
- Service matching was left unchanged and the service results stayed the same.
- Removed files that were not needed, updated .gitignore and pushed the final code to GitHub.