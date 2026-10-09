# Python 3.11 slim – downloads the embedding model at build time
FROM python:3.11-slim

# Set working directory
WORKDIR /app
ENV HF_HOME=/app/.cache/huggingface

# Install system deps needed for some Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --system --create-home --uid 10001 appuser \
    && mkdir -p /app/data "$HF_HOME" \
    && chown -R appuser:appuser /app

# Copy requirements and install (separate layer for caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download the embedding model so the first request is fast
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

# Copy application code
COPY --chown=appuser:appuser app/ app/
COPY --chown=appuser:appuser data/ data/
COPY --chown=appuser:appuser scripts/ scripts/
COPY --chown=appuser:appuser eval/ eval/

# Copy env example (actual .env mounted via docker-compose)
COPY --chown=appuser:appuser .env.example .env.example

RUN chown -R appuser:appuser /app

USER appuser

# Run with a single worker (vector store is in-memory)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

EXPOSE 8000
