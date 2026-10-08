# Python 3.11 slim – downloads the embedding model at build time
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system deps needed for some Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install (separate layer for caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download the embedding model so the first request is fast
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

# Copy application code
COPY app/ app/
COPY data/ data/
COPY scripts/ scripts/
COPY eval/ eval/

# Copy env example (actual .env mounted via docker-compose)
COPY .env.example .env.example

# Run with a single worker (vector store is in-memory)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

EXPOSE 8000
