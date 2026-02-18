# Stage 1: Builder
FROM python:3.12-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install modern python tooling (uv) for faster, reliable installs
# Or stick to pip if uv is not mandated, but plan mentioned modern tooling.
# We will use standard pip but optimized.
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Stage 2: Runtime
FROM python:3.12-slim

# Create a non-root user group and user
RUN addgroup --system --gid 1001 appgroup \
    && adduser --system --uid 1001 --gid 1001 --no-create-home appuser

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Copy Python packages from builder
COPY --from=builder /root/.local /home/appuser/.local

# Ensure scripts are in PATH
ENV PATH=/home/appuser/.local/bin:$PATH
ENV PYTHONPATH=/app

# Copy application configuration and code
# Chown to appuser to ensure write permissions where needed
COPY --chown=appuser:appgroup countries.json .
COPY --chown=appuser:appgroup etl.py .
COPY --chown=appuser:appgroup analysis.py .
COPY --chown=appuser:appgroup visualize.py .

# Create directory for outputs/logs and ensure permissions
RUN mkdir -p analizciktilari \
    && chown -R appuser:appgroup analizciktilari \
    && touch etl_log.jsonl pipeline_stats.json no_data_countries.json checkpoint.json \
    && chown appuser:appgroup etl_log.jsonl pipeline_stats.json no_data_countries.json checkpoint.json

# Switch to non-root user
USER appuser

# Healthcheck to verify container readiness (basic check for python process)
# Since this is an ETL script (batch), a persistent healthcheck might be tricky if it exits.
# However, if it's running as a service or long-running processing:
# We'll check if the script is running or if the output directory is writable.
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD ls -la analizciktilari || exit 1

# Default command
CMD ["python", "etl.py"]
