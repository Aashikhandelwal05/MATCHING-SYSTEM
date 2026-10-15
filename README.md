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
# With real embedding model (requires internet for first run)
python eval/evaluate.py --backend sentence_transformers

# With dummy backend (offline)
python eval/evaluate.py --backend dummy
```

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
- `data/services.csv` — 320 listings (240 services across 20 categories × 12 services, plus 80 products across 8 categories × 10 products)
- `data/services.json` — same data as JSON
- `data/sample_requests.json` — 25 sample client forms
- `data/golden_queries.json` — 40 evaluation queries

---

## Seeding the Database

```bash
python scripts/seed_db.py
```

Safe to run multiple times — existing service codes are not duplicated; embeddings are refreshed from current listing text.

---

## How Matching Works

1. **Validate & Save** — Pydantic validates the request form; it is saved to `customer_requests`.
2. **Hard Filter** — `filter_service.py` checks: `available`, city/remote, duration window, budget. Hidden services are excluded entirely.
3. **Similarity** — The request text is embedded with `all-MiniLM-L6-v2`. Service text is `{category} service: {name}. {description}`. Cosine similarity is computed against all service embeddings (dot product on L2-normalised vectors). Services below `MIN_SIMILARITY` (default 0.30) are dropped.
4. **Weighted Score** — `ranking_service.py` combines similarity (60%), price (15%), location (10%), rating (10%), and duration fit (5%) into a 0–100 score. Pinned services sort first among eligible results.
5. **Explain & Save** — `explanation_service.py` generates match reasons. Only returned results are saved to `match_results`.

---

## API Endpoints

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/health` | None | Status and services loaded |
| GET | `/api/v1/health` | None | Same health payload (versioned URL) |
| POST | `/api/v1/records` | ✓ | Add one service |
| POST | `/api/v1/records/bulk` | ✓ | Bulk upload CSV or JSON (max 5 MB, 1000 rows) |
| GET | `/api/v1/records/{id}` | ✓ | Get one service |
| DELETE | `/api/v1/records/{id}` | ✓ | Delete service + embedding |
| POST | `/api/v1/match` | ✓ | Run matching pipeline |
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
- **Data reset after this schema update**: There are no migrations. Delete the development SQLite file (normally `matching_system.db`) and run `python scripts/seed_db.py` again. The seed contains 320 listings: 240 services and 80 products.
- **Products**: Product records use `item_type: "product"`, fixed prices, nullable duration fields, and `stock`. For match requests, `duration_hours` is optional and `item_type` accepts `service`, `product`, or `any` (the default). `limit` defaults to 10 and accepts 1–50; `count` reports all eligible items and `returned` reports the list size. For products, `remote_available` means delivery is available.
- **Pin override**: A pin only reorders eligible services; it never bypasses hard constraints. A hidden service is excluded from all outputs, including `include_ineligible=true`.
- **Low similarity**: Services dropped for low similarity are never shown, even with `include_ineligible=true`. If all are dropped, `count=0` is returned with a descriptive message.
