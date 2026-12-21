# team-runner (2026-12-01, P1-NET-team-mcp-run-code-tests-throwaway): the image team-mcp's run_code tool starts
# for `pytest` and `ruff check`. Network is only used at BUILD time (pinned versions from PyPI); every run is
# `--network none --read-only --cap-drop ALL --user 65534`, so nothing installs or phones home while tests run.
# Base = the python:3.12.16-slim already on the NUC (same tag the other NUC images use).
# OUTCOME: see the ticket's History (Review lines) for the build and the no-network test.
FROM python:3.12.16-slim
RUN pip install --no-cache-dir pytest==8.3.4 ruff==0.8.4 \
 && useradd -u 65534 -o -M -d /work -s /usr/sbin/nologin runner 2>/dev/null || true
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp RUFF_CACHE_DIR=/tmp/ruff-cache
WORKDIR /work
USER 65534
