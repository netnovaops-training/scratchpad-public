# Abyss (2026-11-24). Default target = runtime. `docker build --target test` adds the test-only dependency.
FROM python:3.12-slim AS app
WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app.py /app/
COPY static/ /app/static/
ENV ABYSS_DATA=/data
RUN mkdir -p /data && chown 1000:1000 /data
USER 1000:1000
EXPOSE 8300
HEALTHCHECK --interval=60s --timeout=10s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8300/healthz',timeout=5).status==200 else 1)"
# No access log: item ids are link credentials (once.py kept none either). The app prints one line per open: id prefix + view code.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8300", "--no-server-header", "--no-access-log"]

FROM app AS test
USER root
COPY requirements-test.txt /app/
RUN pip install --no-cache-dir -r /app/requirements-test.txt
COPY test_abyss.py /app/
USER 1000:1000
CMD ["python", "test_abyss.py"]

FROM app AS runtime
