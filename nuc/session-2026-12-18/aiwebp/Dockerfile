# ai-art-webp (12-18): Pillow only, for bin/ai_art_webp.py (the NUC host has no Pillow). Runs as the server user.
FROM python:3.12.16-slim@sha256:a0e2dd78cc679ddfffea960fe45ecfcff9ac2f68d67917a0edfcde5c2100151b
RUN pip install --no-cache-dir pillow==13.0.0
USER 1000:1000
WORKDIR /w
COPY ai_art_webp.py /w/
ENTRYPOINT ["python", "/w/ai_art_webp.py"]
