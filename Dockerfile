# ==============================
# Stage 1: Builder
# ==============================
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Create virtual environment
RUN python -m venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"

# Copy requirements
COPY requirements.txt .

# Install dependencies
RUN python -m pip install \
    --no-cache-dir \
    --retries=20 \
    --timeout=600 \
    --index-url https://pypi.org/simple \
    -r requirements.txt


# ==============================
# Stage 2: Runtime
# ==============================
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PATH="/opt/venv/bin:$PATH"
ENV OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1
ENV MKL_NUM_THREADS=1
ENV UVICORN_WORKERS=1

WORKDIR /app

# Install only required runtime libraries
RUN apt-get update && apt-get install -y --no-install-recommends \
    libxcb1 \
    libx11-6 \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd --create-home --uid 10001 appuser

# Copy virtual environment
COPY --from=builder /opt/venv /opt/venv

# Copy application
COPY --chown=appuser:appuser app/ ./app/
COPY --chown=appuser:appuser alembic.ini ./alembic.ini
COPY --chown=appuser:appuser migrations/ ./migrations/

# Create runtime directories with non-root ownership (needed for logs, uploads, InsightFace cache, and named volumes)
RUN mkdir -p /app/logs /app/uploads /home/appuser/.insightface \
    && chown -R appuser:appuser /app/logs /app/uploads /home/appuser/.insightface

# Run as non-root
USER appuser

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${UVICORN_WORKERS:-1}"]