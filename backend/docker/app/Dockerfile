# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm

# System deps for psycopg2, python-magic, pdfplumber, sentence-transformers
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmagic1 \
    libpq-dev \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install uv for fast dependency resolution
RUN pip install --no-cache-dir uv

# Copy dependency manifest — this is the cache key for the pip install layer.
# Changing source code will NOT invalidate this layer.
COPY pyproject.toml .

# Install only the external dependencies declared in pyproject.toml.
# The local `app` package is NOT installed here; it is made importable via
# PYTHONPATH below. This keeps the layer cached even when src/ changes.
RUN --mount=type=cache,target=/root/.cache/uv \
    python3 -c \
    "import tomllib,subprocess; d=tomllib.load(open('pyproject.toml','rb')); subprocess.check_call(['uv','pip','install','--system']+d['project']['dependencies'])"

# Copy application source (does not invalidate the pip install layer above)
COPY src/ ./src/
COPY migrations/ ./migrations/
COPY alembic.ini .
COPY docker/app/entrypoint.sh /entrypoint.sh

RUN chmod +x /entrypoint.sh

# Make src/app importable without an editable install
ENV PYTHONPATH=/app/src

# Non-root user for security
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app && \
    mkdir -p /data/uploads /data/kb_watch && \
    chown -R appuser:appuser /data
USER appuser

EXPOSE 8000

ENTRYPOINT ["/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
