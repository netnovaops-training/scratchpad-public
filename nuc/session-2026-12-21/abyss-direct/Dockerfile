# abyss-direct (2026-12-21, P1-UI-abyss-novashare-simplify-memory-send): RAM-only encrypted one-time sends.
# Same pinned base as ../Dockerfile (python:3.12-slim, Python 3.12.16, Debian 13, pulled 2026-11-24) and the same
# libzstd1 fix. Runs read-only with no volumes and no swap (compose); nothing here writes a file at run time.
FROM python:3.12-slim@sha256:a0e2dd78cc679ddfffea960fe45ecfcff9ac2f68d67917a0edfcde5c2100151b AS app
RUN apt-get update && apt-get install -y --no-install-recommends --only-upgrade libzstd1 && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY direct.py /app/
COPY static/ /app/static/
USER 1000:1000
EXPOSE 8310
HEALTHCHECK --interval=60s --timeout=10s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8310/healthz',timeout=5).status==200 else 1)"
# No access log: a send id in a path is half a credential. direct.py prints only counts.
CMD ["uvicorn", "direct:app", "--host", "0.0.0.0", "--port", "8310", "--no-server-header", "--no-access-log", "--log-level", "warning"]

FROM app AS test
USER root
RUN pip install --no-cache-dir httpx==0.28.1
COPY test_direct.py /app/
USER 1000:1000
CMD ["python", "test_direct.py"]

FROM app AS runtime
