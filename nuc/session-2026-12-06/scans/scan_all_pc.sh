#!/usr/bin/env bash
# scan_all.sh - one security scan pass over this machine's containers and code (2026-12-06, Jason: "run each scan").
# Runs only official scanner images (no installs): trivy (containers: known CVEs, HIGH+CRITICAL), gitleaks (secrets,
# values REDACTED in the report), semgrep (code bugs + insecure patterns, p/default rules), osv-scanner (dependency
# lockfiles vs the OSV database). Read-only on everything it scans; reports go to $OUT (700). Never prints a secret.
# Usage: scan_all.sh OUT_DIR REPO_DIR [REPO_DIR ...]
set -u
OUT="$1"; shift
mkdir -p "$OUT" && chmod 700 "$OUT"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/scan.log"; }
TRIVY=aquasec/trivy:latest
GITLEAKS=zricethezav/gitleaks:latest
SEMGREP=semgrep/semgrep:latest
OSV=ghcr.io/google/osv-scanner:latest
for i in $TRIVY $GITLEAKS $SEMGREP $OSV; do docker image inspect "$i" >/dev/null 2>&1 || docker pull -q "$i" >/dev/null; done
log "images ready"

# 1. trivy: every image a running container uses
mkdir -p "$OUT/trivy"
docker ps --format '{{.Image}}' | sort -u > "$OUT/trivy/images.txt"
log "trivy: $(wc -l < "$OUT/trivy/images.txt") images"
while read -r img; do
  safe=$(printf %s "$img" | tr -c 'A-Za-z0-9._-' '_')
  docker run --rm -v //var/run/docker.sock:/var/run/docker.sock:ro -v trivy-cache:/root/.cache/ \
    "$TRIVY" image --quiet --scanners vuln --severity HIGH,CRITICAL --format json "$img" \
    > "$OUT/trivy/$safe.json" 2>> "$OUT/trivy/errors.log" || echo "$img" >> "$OUT/trivy/failed.txt"
done < "$OUT/trivy/images.txt"
log "trivy done"

# 2-4. per repo: gitleaks, semgrep, osv-scanner
for repo in "$@"; do
  [ -d "$repo" ] || { log "skip (missing) $repo"; continue; }
  name=$(basename "$repo" | tr -c 'A-Za-z0-9._-' '_')
  mkdir -p "$OUT/$name"
  docker run --rm -v "$repo":/src:ro -v "$OUT/$name":/out "$GITLEAKS" dir /src --redact --no-banner \
    --report-format json --report-path /out/gitleaks.json --exit-code 0 >/dev/null 2>> "$OUT/$name/errors.log"
  docker run --rm -v "$repo":/src:ro -v "$OUT/$name":/out -w /src "$SEMGREP" semgrep scan --config p/default \
    --metrics off --quiet --json --output /out/semgrep.json \
    --exclude node_modules --exclude target --exclude .git --exclude archive --exclude '*.min.js' >/dev/null 2>> "$OUT/$name/errors.log"
  docker run --rm -v "$repo":/src:ro "$OSV" scan source -r /src --format json > "$OUT/$name/osv.json" 2>> "$OUT/$name/errors.log"
  log "repo done: $repo"
done

# 5. CISA KEV list (vulnerabilities being exploited in the wild right now), for matching against trivy results
curl -fsS -m 60 -o "$OUT/kev.json" https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json \
  && log "kev downloaded" || log "kev download failed"
log "ALL DONE"
