#!/usr/bin/env bash
# scan_all.sh - one security scan pass over this machine's containers and code (2026-12-06, Jason: "run each scan").
# Runs only official scanner images (no installs): trivy (containers: known CVEs, HIGH+CRITICAL), gitleaks (secrets,
# values REDACTED in the report), semgrep (code bugs + insecure patterns, p/default rules), osv-scanner (dependency
# lockfiles vs the OSV database). Read-only on everything it scans; reports go to $OUT (700). Never prints a secret.
# Usage: scan_all.sh OUT_DIR REPO_DIR [REPO_DIR ...]
#   ZAP_TARGETS=<file of URLs> also runs the OWASP ZAP baseline (passive only: it crawls ~1 min and reads the
#   answers; it sends no attacks) against each URL. Only point it at Jason's own sites.
# 2026-12-07 (Jason: "what about the OWASP framework to be scanned in"): semgrep now also runs the OWASP Top 10
#   rule pack (p/owasp-top-ten) next to p/default, and the ZAP baseline (OWASP's web scanner) covers the live pages.
#   One file for NUC and PC: on Git Bash the docker socket path needs a double slash (WAS a separate scan_all_pc.sh).
set -u
case "$(uname -s)" in MINGW*|MSYS*) SOCK=//var/run/docker.sock ;; *) SOCK=/var/run/docker.sock ;; esac
OUT="$1"; shift
mkdir -p "$OUT" && chmod 700 "$OUT"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/scan.log"; }
TRIVY=aquasec/trivy:latest
GITLEAKS=zricethezav/gitleaks:latest
SEMGREP=semgrep/semgrep:latest
OSV=ghcr.io/google/osv-scanner:latest
ZAP=zaproxy/zap-stable:latest
for i in $TRIVY $GITLEAKS $SEMGREP $OSV; do docker image inspect "$i" >/dev/null 2>&1 || docker pull -q "$i" >/dev/null; done
log "images ready"

# 1. trivy: every image a running container uses
mkdir -p "$OUT/trivy"
docker ps --format '{{.Image}}' | sort -u > "$OUT/trivy/images.txt"
log "trivy: $(wc -l < "$OUT/trivy/images.txt") images"
while read -r img; do
  safe=$(printf %s "$img" | tr -c 'A-Za-z0-9._-' '_')
  docker run --rm -v "$SOCK":/var/run/docker.sock:ro -v trivy-cache:/root/.cache/ \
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
  docker run --rm -v "$repo":/src:ro -v "$OUT/$name":/out -w /src "$SEMGREP" semgrep scan --config p/default --config p/owasp-top-ten \
    --metrics off --quiet --json --output /out/semgrep.json \
    --exclude node_modules --exclude target --exclude .git --exclude archive --exclude '*.min.js' >/dev/null 2>> "$OUT/$name/errors.log"
  docker run --rm -v "$repo":/src:ro "$OSV" scan source -r /src --format json > "$OUT/$name/osv.json" 2>> "$OUT/$name/errors.log"
  log "repo done: $repo"
done

# 5. OWASP ZAP baseline (passive) on the live pages, if a target list was given
if [ -n "${ZAP_TARGETS:-}" ] && [ -f "$ZAP_TARGETS" ]; then
  docker image inspect "$ZAP" >/dev/null 2>&1 || docker pull -q "$ZAP" >/dev/null
  mkdir -p "$OUT/zap" && chmod 777 "$OUT/zap"   # the ZAP image runs as user zap (uid 1000) and writes here
  while read -r url; do
    case "$url" in https://*) ;; *) continue ;; esac
    safe=$(printf %s "$url" | sed 's#https://##' | tr -c 'A-Za-z0-9._-' '_')
    docker run --rm -v "$OUT/zap":/zap/wrk:rw "$ZAP" zap-baseline.py -t "$url" -m 1 -T 5 -I \
      -J "$safe.json" >/dev/null 2>> "$OUT/zap/errors.log" || echo "$url" >> "$OUT/zap/failed.txt"
  done < "$ZAP_TARGETS"
  log "zap done: $(ls "$OUT/zap"/*.json 2>/dev/null | wc -l) pages"
fi

# 6. CISA KEV list (vulnerabilities being exploited in the wild right now), for matching against trivy results
curl -fsS -m 60 -o "$OUT/kev.json" https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json \
  && log "kev downloaded" || log "kev download failed"
log "ALL DONE"
