# Matching System — TechHertz Innovations Pvt. Ltd.

A backend service that matches client service requests with registered service providers using semantic similarity and hard business constraints.

---

## What the System Does

Service providers register their services (plumbing, tutoring, web design, etc.) with constraints: location, remote availability, price, duration range. A client submits a request form. The system filters providers against hard constraints, ranks the survivors using a pretrained embedding model and a weighted score, and returns results from best to least match — each with a score and 2–3 reasons.

---

## Architecture (5 lines)

1. **Config** — `app/config.py` reads all settings from environment variables / `.env`.
2. **Database** — SQLModel/SQLAlchemy tables; SQLite for dev, Postgres-ready with no schema change.
3. **Embedding** — `SentenceTransformerBackend` (real) or `DummyBackend` (offline/test); vectors stored in DB as BLOB, also kept in a NumPy matrix in RAM for fast dot-product similarity.
4. **Pipeline** — `filter_service` → `matching_service` → `ranking_service` → `explanation_service`, all pure functions; the `match` router orchestrates them and persists every result.
5. **API** — FastAPI with Swagger at `/docs`; endpoints under `/api/v1` require `X-API-Key` except public `/api/v1/health`; `/health` is also public.

---

## Setup — Virtual Environment

```bash
# 1. Clone and enter project
cd "matching-system"

# 2. Create a virtual environment
python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate # Linux/macOS

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy and configure env file
cp .env.example .env
# Edit .env to set your API_KEY and other settings

# 5. Generate dummy data (if not already present)
python scripts/generate_dummy_data.py

# 6. Seed the database
python scripts/seed_db.py

# 7. Start the API
uvicorn app.main:app --reload --workers 1
```

---

## Setup — Docker

```bash
# 1. Copy and configure env file
cp .env.example .env

# 2. Build and start
docker-compose up --build

# 3. Check health
curl http://localhost:8000/health
```

---

## Running the API

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
```

> **Important:** Use exactly **one worker**. The vector store lives in RAM; multiple workers would have inconsistent state.

Swagger UI: http://localhost:8000/docs

---

## Running the Tests

```bash
# All tests (uses dummy backend, no internet needed)
pytest tests/ -v

# With coverage
pytest tests/ -v --tb=short
```

---

## Running the Evaluation

```bash
# With the configured Sentence Transformer embedding model
python eval/evaluate.py --backend sentence_transformers

# With dummy backend (offline)
python eval/evaluate.py --backend dummy
```

Latest measured results on the 66 golden queries (1,000 services and 400 products):

| Pipeline | Overall Precision@5 | Spec Precision@5 | Mixed-query average | Precision@10 | MRR@10 | Hit Rate@10 | Empty queries | Average latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Bi-Encoder fallback (earlier run) | 0.9848* | 0.9300 | 0.8333 | 0.9848 | 0.9848 | 0.9848 | 0 | 55.04 ms |
| Cross-Encoder enabled; local fallback used (latest run) | 0.9848* | 0.9300 | 0.8333 | 0.9848 | 0.9848 | 0.9848 | 0 | 49.89 ms |
| Cross-Encoder active | Not measured: no local model snapshot was found | — | — | — | — | — | — | — |

Both measured runs used `all-MiniLM-L6-v2` for embeddings. In the latest run, `CROSS_ENCODER_ENABLED=true`, but the model resolver did not find a local snapshot, so matching used the Bi-Encoder fallback. `*` Overall Precision@5 is calculated from the reported service (1.0000), product (1.0000), and mixed (0.8333) averages across 40, 20, and 6 queries respectively. The Cross-Encoder loader resolves local snapshots only and does not download model files during matching. Re-run evaluation after confirming `cross-encoder/ms-marco-MiniLM-L-6-v2` is cached where the active Python environment can see it.

---

## Demo

Run the demo script against a running API server. The script reads `API_KEY` from the environment or from the project's `.env` file automatically.

```bash
# Default — runs sample request 1
python scripts/demo.py

# Run a specific sample request (1-based index)
python scripts/demo.py --sample 3

# Run all 25 sample requests one after another
python scripts/demo.py --all

# Run a custom one-off request (service-needed, city, budget are required)
python scripts/demo.py --service-needed "plumber for water leak" --city Jaipur --budget 3000

# Custom request with optional duration and row limit
python scripts/demo.py --service-needed "yoga trainer" --city Mumbai --budget 2000 --duration 1.5 --limit 5

# Include ineligible results (out-of-city, over-budget, etc.)
python scripts/demo.py --sample 2 --include-ineligible --limit 10

# Point at a different server
python scripts/demo.py --base-url http://localhost:9000 --sample 1
```

### Example output

```
Sample request 1/25
Request: I need a plumber to fix a water leak in my kitchen | Jaipur | 2.0 hrs | budget 2000.0
Results: 2 eligible services
--------------------------------------------------------------------------------------------------------------------------------------------------
Rank  Score Name                         Category             City               Cost Why
--------------------------------------------------------------------------------------------------------------------------------------------------
1     61.63 Pipeline Leak Detection & R... Plumbing             Jaipur              856 Matches your request for plumbing (similarity 0.45)
2     51.76 Water Tank Cleaning & Maint... Plumbing             Jaipur              826 Matches your request for plumbing (similarity 0.32)
--------------------------------------------------------------------------------------------------------------------------------------------------
```

> **Columns:** `Rank` — position in the ranked list | `Score` — weighted 0–100 score | `Name` — service name (truncated at 28 chars) | `Category` | `City` | `Cost` — total cost for requested duration | `Why` — first match reason (truncated at 60 chars).

---

## Generating Dummy Data

```bash
python scripts/generate_dummy_data.py
```

Writes:
- `data/services.csv` — 1,000 services across 20 categories × 50 services
- `data/services.json` — the same 1,000 service records as JSON
- `data/products.csv` and `data/products.json` — 400 separate products across 8 categories × 50 products
- All generated listings have populated required fields, non-empty descriptions, and complete product spec values; the generator asserts these checks.
- `data/sample_requests.json` — 41 sample client forms, including product-spec examples
- `data/golden_queries.json` — service, 20 product-spec, and 6 mixed-category queries

---

## Seeding the Database

```bash
python scripts/seed_db.py
```

Safe to rerun — removes obsolete product rows from `services`, reconciles service rows to `services.csv`, reloads products from `products.json`, and refreshes embeddings for both types.

---

## How Matching Works

1. **Validate & Save** — Pydantic validates the request form; it is saved to `customer_requests`.
2. **Route & filter** — Explicit `item_type` selects a dataset; `any` uses category prototypes and searches both when close cross-type categories compete. Services retain availability, city/remote, duration, budget, and hidden rules. Products use optional budget and required-spec filters only.
3. **Candidate retrieval** — For each selected domain, the in-memory bi-encoder retrieves up to 25 candidates from visible records in the routed category. Category and hidden status are the only strict candidate filters; service city, budget, duration, availability, and product budget/specs are soft-scored.
4. **Rerank** — When locally cached, `cross-encoder/ms-marco-MiniLM-L-6-v2` reranks the bounded candidate set. It is loaded once on first use and never downloaded by the request path. If unavailable, normalized bi-encoder scores are used. The final score is `0.55 × semantic + 0.35 × constraint/spec + 0.10 × admin/feedback` (0–100), with exact matches ordered ahead of relaxed matches.
5. **Explain & Save** — Results expose semantic, constraint/spec, and final scores, match tier, and a human-readable explanation. Only returned results are saved to `match_results`.

---

## API Endpoints

`POST /api/v1/records` accepts both record types. Send `item_type: "product"` with product fields to store the listing in the separate `products` table; product-shaped bodies with `brand`/`specs` and without service-only fields are also recognized. Product requests do not need `provider_name`, `city`, or `price_type`.

```json
{
  "item_type": "product",
  "code": "TEST-LAPTOP-001",
  "name": "Example Laptop",
  "category": "laptop",
  "brand": "Example",
  "description": "Laptop for programming and everyday work.",
  "price": 55000,
  "specs": {"ram_gb": 16, "storage_gb": 512, "storage_type": "SSD"}
}
```

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/health` | None | Status and services loaded |
| GET | `/api/v1/health` | None | Same health payload (versioned URL) |
| POST | `/api/v1/records` | ✓ | Add a service or product (product uses `item_type: "product"` or a product-shaped body) |
| POST | `/api/v1/records/bulk` | ✓ | Bulk upload services or product rows marked `item_type=product` (max 5 MB, 1000 rows) |
| GET | `/api/v1/records/{id}` | ✓ | Get one service |
| DELETE | `/api/v1/records/{id}` | ✓ | Delete service + embedding |
| POST | `/api/v1/match` | ✓ | Run matching pipeline |
| POST | `/api/v1/products` | ✓ | Product-specific create alias |
| POST | `/api/v1/products/bulk` | ✓ | Product-specific bulk upload alias |
| POST | `/api/v1/feedback` | ✓ | Record user action on a match result |
| POST | `/api/v1/admin/override` | ✓ | Pin or hide a service |
| DELETE | `/api/v1/admin/override/{service_id}` | ✓ | Remove an override |

Auth header: `X-API-Key: <your_api_key>`

---

## Security

`API_KEY` is required; the application will not start when it is missing or empty. Generate a key with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Set the generated value as `API_KEY` in `.env`. In Swagger at `/docs`, select **Authorize**, enter the key in the `X-API-Key` field, and authorize requests. Version 1 intentionally runs with a single Uvicorn worker because its vector store is held in process memory.

---

## Future Improvements

- Alembic database migrations.
- PostgreSQL with pgvector and one shared vector index.
- Rate limiting and role-based admin access.
- Background jobs for bulk imports.
- Metrics and CI security scans.
- Optional LLM-written explanations, with the rule-based explanations as the fallback.

---

## curl Examples

### 1. Match Request

```bash
curl -X POST http://localhost:8000/api/v1/match \
  -H "X-API-Key: <your-api-key>" \
  -H "Content-Type: application/json" \
  -d '{
    "service_needed": "I need a plumber to fix a water leak",
    "city": "Jaipur",
    "duration_hours": 2,
    "budget": 3000,
    "limit": 10
  }'
```

### 2. Bulk Upload (CSV)

```bash
curl -X POST http://localhost:8000/api/v1/records/bulk \
  -H "X-API-Key: <your-api-key>" \
  -F "file=@data/services.csv"
```

### 3. Submit Feedback

```bash
curl -X POST http://localhost:8000/api/v1/feedback \
  -H "X-API-Key: <your-api-key>" \
  -H "Content-Type: application/json" \
  -d '{"match_id": 1, "action": "accept"}'
```

---

## Assumptions

- **Single worker**: The in-memory vector store requires Uvicorn to run with `--workers 1`. For horizontal scaling, the vector store would need to move to a shared cache (e.g., Redis) or be reconstructed per-process from the DB.
- **Embedding model**: `all-MiniLM-L6-v2` from sentence-transformers. The model is downloaded from HuggingFace on first run (or at Docker build time). After that, it runs fully offline.
- **`timeline` field**: Stored in `customer_requests` but not used in scoring — per spec.
- **No fine-tuning**: The pretrained model is used as-is with no training or fine-tuning.
- **SQLite for dev**: The `DATABASE_URL` in `.env` determines the DB. Change it to a Postgres URL with no other code changes.
- **Refresh after changing generated data**: Run `python scripts/generate_dummy_data.py` and then `python scripts/seed_db.py`. The seed reconciles the database to 1,000 service rows and 400 separate product rows.

## Product specs

Structured product features are stored separately from service records in `products`. `services.csv` and `services.json` contain services only; `products.csv` and `products.json` contain products only.

## Product matching

The generated catalog contains 1,000 services and 400 products (50 per category across 8 product categories). Product-only records are exported to `data/products.json` with only `code`, `name`, `brand`, `category`, `price`, `specs`, and `description`. The product table and response omit city, inventory, stock, availability, and duration; service rows retain their existing fields and rules. Run `python scripts/seed_db.py` after regenerating data; it safely refreshes records and embeddings. Cross-encoder settings are `CROSS_ENCODER_ENABLED` and `CROSS_ENCODER_MODEL`; ranking uses local weights only and falls back to the bi-encoder if they are unavailable.

Use the shared `POST /api/v1/match` endpoint with `item_type: "product"`; city and duration are not required, and optional `budget` is the maximum product price. The deterministic parser extracts features from `service_needed`; explicit `specs` and must-have `required_specs` are supported. Product category, optional budget, and required specs are hard filters. Feature coverage (0.60), text similarity (0.30), and price (0.10 when a maximum is supplied) determine the 0–100 score. Configure `PRODUCT_W_FEATURE`, `PRODUCT_W_SIMILARITY`, and `PRODUCT_W_PRICE`; they must be non-negative and sum to 1.0. Without a maximum price, its weight moves to feature coverage.

Example request to the existing match endpoint:

```json
{"service_needed":"laptop with 32GB RAM and 1TB SSD","item_type":"product","budget":120000,"specs":{"ram_gb":32,"storage_gb":1024},"required_specs":["ram_gb","storage_gb"]}
```

The response is one ranked list. Product results include `item_type`, `rank`, `score`, `name`, `category`, `brand`, `price`, `specs`, `spec_matches`, `parsed_specs`, `matched_features`, `missing_features`, and reasons such as `16 GB RAM (you asked for 16 GB)`. Reseed both tables with `python scripts/seed_db.py`; regenerate both catalogs with `python scripts/generate_dummy_data.py`.

**Assumptions:** laptop/notebook/MacBook requests map to `laptop`; phone/smartphone/mobile/iPhone/Android map to `mobile`; recognizable terms for the other existing product categories narrow to those categories. If no category is recognized, all products are compared. Text matching is case-insensitive exact (processor family spelling is normalized), booleans must match exactly, numeric features must meet or exceed the request, and cosine similarity is clamped to [0, 1].

## Matching behavior

- **Products**: Product requests use this same endpoint with `item_type: "product"`; city, duration, availability, and stock do not participate. Product category, optional `budget` maximum, and required specs are hard filters. `limit` defaults to 10 and accepts 1–50.
- **Pin override**: A pin only reorders eligible services; it never bypasses hard constraints. A hidden service is excluded from all outputs, including `include_ineligible=true`.
- **Low similarity**: Services dropped for low similarity are never shown, even with `include_ineligible=true`. If all are dropped, `count=0` is returned with a descriptive message.
