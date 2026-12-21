# scan-tools - one image with every free scanner the Gitea "done" scan uses (T0630, 2026-11-18).
# Built on the NUC: docker build -t scan-tools:2026-11-18 ~/nuc-homelab/ci/scan-tools
# Each tool is copied as a single static binary from its own official image (pinned tags), or pip-installed.
# CodeQL is NOT here on purpose: its CLI is only free for public/open-source code; Semgrep CE stands in.
FROM zricethezav/gitleaks:v8.21.2 AS gitleaks
FROM aquasec/trivy:0.58.1 AS trivy
FROM ghcr.io/google/osv-scanner:v1.9.2 AS osv
FROM hadolint/hadolint:v2.12.0 AS hadolint
FROM koalaman/shellcheck:v0.10.0 AS shellcheck

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates curl jq \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir semgrep==1.99.0 ruff==0.8.4 "setuptools<81"
# setuptools: semgrep 1.99's tracing imports pkg_resources, which python:3.12-slim no longer ships
# (first build 11-18 failed with "No module named 'pkg_resources'").
COPY --from=gitleaks /usr/bin/gitleaks /usr/local/bin/gitleaks
COPY --from=trivy /usr/local/bin/trivy /usr/local/bin/trivy
COPY --from=osv /osv-scanner /usr/local/bin/osv-scanner
COPY --from=hadolint /bin/hadolint /usr/local/bin/hadolint
COPY --from=shellcheck /bin/shellcheck /usr/local/bin/shellcheck
# Gitea's runner needs node for JS actions; we use none (plain shell steps only), so no node here.
RUN useradd -m scan
USER scan
WORKDIR /work
