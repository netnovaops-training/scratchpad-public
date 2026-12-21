# weather-validation image: Alpine/Python, no ports, non-root, runs with a read-only root filesystem.
# One image, several commands (reference, forecast, score, export, nightly, discover, import-model).
#   docker build -t weather-validation .
#   docker build --target test -t weather-validation-test .
FROM python:3.12-alpine AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN addgroup -S -g 10001 app && adduser -S -u 10001 -G app -H -h /nonexistent -s /sbin/nologin app
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY common.py config.toml discover.py export_parquet.py forecast_logger.py forecast_sources.py http_client.py \
     ref_sources.py reference_loader.py schema.py score_forecasts.py validation.py ./
COPY sql ./sql

FROM base AS test
COPY requirements-test.txt .
RUN pip install -r requirements-test.txt
COPY tests ./tests
USER app
ENTRYPOINT ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
CMD ["tests"]

FROM base AS final
USER app
# Healthy = the last PASS is recent (status file on the /tmp tmpfs). Services set their own max age.
HEALTHCHECK --interval=10m --timeout=10s --start-period=5m --retries=1 \
  CMD ["python", "/app/validation.py", "healthcheck", "--max-age-hours", "30"]
ENTRYPOINT ["python", "/app/validation.py"]
CMD ["config-check"]
