# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

# ─── Builder Stage ───
FROM python:3.14-slim AS builder

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# ─── Runtime Stage ───
FROM python:3.14-slim AS runtime

WORKDIR /app

# /version reports this (WO-08). Pass it at build time, e.g.
#   docker compose build --build-arg PFGOD_BUILD_DATE=2026-12-14
# Left empty, /version reports null rather than the request time.
ARG PFGOD_BUILD_DATE=
ENV PFGOD_BUILD_DATE=${PFGOD_BUILD_DATE}

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libsqlite3-0 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN groupadd -r pathfinder && useradd -r -g pathfinder pathfinder

# Copy Python packages from builder
COPY --from=builder /usr/local/lib/python3.14/site-packages /usr/local/lib/python3.14/site-packages
COPY --from=builder /usr/local/bin/ /usr/local/bin/

# Copy application code. No .env is baked in: settings come from the
# environment (docker-compose.yml) so an example file never becomes config.
COPY app/ ./app/

# /data holds campaigns, rules DBs and TLS files. Compose bind-mounts ./data
# here and runs as PFGOD_UID:PFGOD_GID, so the host directory's owner writes
# it; nothing chowns a host mount. Without a mount, the image's own /data is
# writable by any runtime user.
ENV PFGOD_DATA_DIR=/data \
    HOME=/tmp
RUN mkdir -p /data && chmod 1777 /data

# Switch to non-root user
USER pathfinder

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -k -f https://localhost:8000/health || curl -f http://localhost:8000/health || exit 1

# Expose port
EXPOSE 8000

# Run the application
CMD ["python", "-m", "app.main"]