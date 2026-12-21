#!/usr/bin/env bash
# weekly_scan.sh - Sunday 02:30 security scan of the NUC, new findings become tickets (2026-12-07).
# Ticket P1-SEC-patch-cve-watch-every-machine-container part 9/9. Runs ~/bin/scan_all.sh (trivy on every running
# image, gitleaks/semgrep/osv on the repos, CISA KEV list) into ~/scans/<date>, then ~/learning-src/scan_findings.py,
# which opens tickets for NEW KEV / secret / patchable-critical findings only (baseline 2026-12-07). When tickets were
# opened, one line goes to ~/scan-findings.alert (mailed 05:20 by nuc_alert_mail.py). Scan folders older than 60
# days go to the trash. Log: ~/scans/weekly.log. Sunday 02:30 keeps clear of the Mon/Wed/Sat 03:00 OS updates.
set -u
DAY=$(date +%F)
OUT="$HOME/scans/$DAY"
LOG="$HOME/scans/weekly.log"
REPOS=("$HOME/nuc-homelab" "$HOME/learning-src" "$HOME/homelab-site" "$HOME/actual-mcp" "$HOME/scratchpad")
echo "== $(date '+%F %T') weekly scan start" >> "$LOG"
bash "$HOME/bin/scan_all.sh" "$OUT" "${REPOS[@]}" >> "$LOG" 2>&1
line=$(cd "$HOME/learning-src" && python3 scan_findings.py "$OUT" NUC 2>> "$LOG")
echo "$line" >> "$LOG"
case "$line" in
  *"tickets opened 0, noted 0"*) ;;
  *"tickets opened"*) echo "[$(date '+%F %T')] weekly scan: $line (see /todo, tickets tagged [scan])" >> "$HOME/scan-findings.alert" ;;
  *) echo "[$(date '+%F %T')] weekly scan: findings step failed, see ~/scans/weekly.log" >> "$HOME/scan-findings.alert" ;;
esac
find "$HOME/scans" -maxdepth 1 -type d -name '20[0-9][0-9]-*' -mtime +60 -exec trash-put {} + 2>> "$LOG"
echo "== $(date '+%F %T') weekly scan done" >> "$LOG"
