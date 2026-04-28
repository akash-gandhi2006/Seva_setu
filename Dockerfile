# ==============================================================================
# Dockerfile — SevaSetu NGO Platform
#
# Multi-stage build for a lean, production-ready Cloud Run image.
#
# Build:   docker build -t sevasetu-api .
# Run:     docker run -p 8080:8080 --env-file .env sevasetu-api
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Builder
# Install dependencies in an isolated layer so the final image stays small.
# ------------------------------------------------------------------------------
FROM python:3.11-slim AS builder

# Prevents Python from writing .pyc files and buffers stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install build tools needed by some packages (e.g. grpcio)
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first — leverages Docker layer cache.
# Only re-runs pip install when requirements.txt changes.
COPY requirements.txt .
RUN pip install --upgrade pip \
 && pip install --no-cache-dir --prefix=/install -r requirements.txt


# ------------------------------------------------------------------------------
# Stage 2: Final runtime image
# ------------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    # Cloud Run injects PORT; default to 8080 if running locally via Docker.
    PORT=8080

WORKDIR /app

# Copy only the installed packages from the builder stage (no build tools)
COPY --from=builder /install /usr/local

# Copy application source (credentials are excluded via .dockerignore)
COPY . .

# Run as a non-root user — security best practice for containers
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser
USER appuser

# Expose the port Cloud Run will route traffic to
EXPOSE 8080

# Health check — mirrors the /health endpoint defined in main.py
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:${PORT}/health')"

# Start uvicorn.
# --host 0.0.0.0  → accept traffic from Cloud Run's internal network
# --port $PORT    → read the port Cloud Run injects at runtime
# --workers 1     → single worker; Cloud Run scales by spawning new containers
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
