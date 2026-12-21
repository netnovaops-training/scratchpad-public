# Abyss (2026-11-24). Default target = runtime. `docker build --target test` adds the test-only dependency.
# Abyss Stream: the noVNC client files come from Alpine's novnc package (the same pinned base as abyss-rb) and are
# served by Abyss itself (/static/novnc/), never by a stream member.
FROM alpine:3.22@sha256:49340b346798875b5592e5d420241f2f9cfba5f47e62ebb1446a1b34734e898f AS novnc
RUN apk add --no-cache novnc

# Pinned by digest (audit 2026-11-24 #21): python:3.12-slim = Python 3.12.16 on Debian 13, pulled 2026-11-24.
# Refresh on purpose: docker pull python:3.12-slim, take the new RepoDigest, rebuild with --pull, Trivy, test.
FROM python:3.12-slim@sha256:a0e2dd78cc679ddfffea960fe45ecfcff9ac2f68d67917a0edfcde5c2100151b AS app
WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app.py find.py album.py share.py trim.py managed.py /app/
COPY static/ /app/static/
COPY --from=novnc /usr/share/novnc/core /app/novnc/core
COPY --from=novnc /usr/share/novnc/vendor /app/novnc/vendor
ENV ABYSS_DATA=/data
# /index: the Find index (step 3; a named volume live, so it is never in the home-folder backup)
RUN mkdir -p /data /index && chown 1000:1000 /data /index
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
COPY test_abyss.py test_album.py test_share.py test_trim.py test_pdf.py test_managed.py /app/
USER 1000:1000
CMD ["python", "test_abyss.py"]

FROM app AS runtime
