#!/usr/bin/env bash
# scan_cycle.sh - the scheduled security scan, Tue / Thu / Sat (Jason 2026-12-07: "T Th and Sat instead of daily").
# One pass on THIS machine, then KEV hits and OWASP ZAP Highs become tickets on the NUC (scan_tickets.py).
#   NUC: cron 01:30 Tue/Thu/Sat     scan_cycle.sh
#   PC:  Task Scheduler 00:30 Tue/Thu/Sat (Git Bash)   scan_cycle.sh   -> copies its folder to the NUC, tickets there
# Scanners (official images only, read-only on what they scan): trivy, gitleaks, semgrep (p/default + OWASP Top 10),
# osv-scanner, and on the NUC the OWASP ZAP baseline (passive) on the live pages. Reports: ~/scans/<date>[-pc]/ (700).
# Never prints a secret. Log: <out>/scan.log; one line per run in ~/scans/cycle.log.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
DAY=$(date +%F)
case "$(uname -s)" in
  MINGW*|MSYS*)
    MACHINE=PC; OUT="D:/scans/$DAY"; PY="py -3.14 -I"
    REPOS=("C:/Users/USER/Projects/tickets" "C:/Users/USER/Projects/portfolio" "C:/Users/USER/Projects/robin-photo-backup"
           "C:/Users/USER/Projects/Projects-repo" "C:/Users/USER/Projects/reviews" "C:/Users/USER/Projects/checks"
           "C:/Users/USER/Projects/garden-for-all-rust" "C:/Users/USER/Projects/garden-for-all-website"
           "C:/Users/USER/AndroidStudioProjects/SproutPals" "C:/Users/USER/AndroidStudioProjects/SproutPalsApple"
           "C:/Users/USER/AndroidStudioProjects/GardenApp" "C:/Users/USER/AndroidStudioProjects/CutTheFluff"
           "C:/Users/USER/AndroidStudioProjects/CleanMyPhone" "C:/Jasons New Site/www/ai-stack"
           "C:/Jasons New Site/www/Kitchen" "C:/Jasons New Site/www/Mom" "C:/Jasons New Site/www/Casey"
           "C:/Jasons New Site/www/recipe-app" "D:/scratchpad")
    ZAP_TARGETS="" ;;
  *)
    MACHINE=NUC; OUT="$HOME/scans/$DAY"; PY="python3"
    REPOS=("$HOME/nuc-homelab" "$HOME/learning-src" "$HOME/homelab-site" "$HOME/actual-mcp" "$HOME/scratchpad")
    ZAP_TARGETS="$HERE/zap_targets.txt" ;;
esac
export ZAP_TARGETS
"$HERE/scan_all.sh" "$OUT" "${REPOS[@]}" > /dev/null 2>&1
$PY "$HERE/scan_summarize.py" "$OUT" > "$OUT/summary.md" 2>> "$OUT/scan.log"
if [ "$MACHINE" = NUC ]; then
  res=$(python3 "$HERE/scan_tickets.py" "$OUT" --machine NUC 2>&1 | tail -1)
else
  # the tickets live on the NUC: copy the folder there (reports only, no secrets: gitleaks runs with --redact)
  scp -q -r "$OUT" "server@100.64.0.10:scans/$DAY-pc" \
    && res=$(ssh server@100.64.0.10 "python3 ~/nuc-homelab/bin/scan_tickets.py ~/scans/$DAY-pc --machine PC" 2>&1 | tail -1) \
    || res="copy to NUC failed"
fi
echo "[$(date '+%F %T')] $MACHINE $OUT: $res" >> "$HOME/scans/cycle.log" 2>/dev/null || true
if [ "$MACHINE" = NUC ]; then
  cd "$HOME/nuc-homelab" && git add tickets TODO.md DONE-LOG.md 2>/dev/null \
    && git -c user.name="$(git config user.name)" -c user.email="$(git config user.email)" commit -qm "Scan $DAY: $res" 2>/dev/null || true
fi
