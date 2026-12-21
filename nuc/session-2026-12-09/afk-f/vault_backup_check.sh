#!/usr/bin/env bash
# vault_backup_check.sh (afk 2026-12-09) - did last night's root vault-backup finish? Exit 0 = yes, 1 = no.
# The Kuma push monitor "Backup: vault-backup" (added 12-08, token ~/.kuma-push/vault-backup) never got a heartbeat:
# vault-backup runs from root's cron, so it can't go through jobrun.sh without root. This reads its log instead
# (world-readable) and is run as server: jobrun.sh vault-backup .../vault_backup_check.sh  (01:45, after 00:01 run)
# Yes = the newest "=== backup starting ===" is under 26 h old and a "=== backup finished" line follows it.
# Status: tested 12-09 on the live log (ok), a 2-day-old copy (stale) and a copy cut before "finished" (unfinished).
set -u
LOG="${VAULT_BACKUP_LOG:-/mnt/vault/backups/backup.log}"
[ -r "$LOG" ] || { echo "$(date '+%F %R') vault-backup: no log at $LOG (vault not mounted?)"; exit 1; }
start_line=$(grep -n "=== backup starting ===" "$LOG" | tail -1)
[ -n "$start_line" ] || { echo "$(date '+%F %R') vault-backup: no run in the log"; exit 1; }
n=${start_line%%:*}
when=$(sed -E 's/^[0-9]+:\[([0-9-]+ [0-9:]+)\].*/\1/' <<<"$start_line")
age_h=$(( ( $(date +%s) - $(date -d "$when" +%s) ) / 3600 ))
if [ "$age_h" -ge 26 ]; then echo "$(date '+%F %R') vault-backup: last run started $when (${age_h} h ago)"; exit 1; fi
if ! tail -n +"$n" "$LOG" | grep -q "=== backup finished"; then
  echo "$(date '+%F %R') vault-backup: run of $when did not finish"; exit 1
fi
echo "$(date '+%F %R') vault-backup: run of $when finished"
