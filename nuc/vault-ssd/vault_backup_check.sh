#!/usr/bin/env bash
# vault_backup_check.sh (afk 2026-12-09) - did last night's root vault-backup finish, and is the vault SSD still
# roomy enough for the next one? Exit 0 = yes to both, 1 = no.
# The Kuma push monitor "Backup: vault-backup" (added 12-08, token ~/.kuma-push/vault-backup) never got a heartbeat:
# vault-backup runs from root's cron, so it can't go through jobrun.sh without root. This reads its log instead
# (world-readable) and is run as server: jobrun.sh vault-backup .../vault_backup_check.sh  (01:45, after 00:01 run)
# Yes = the newest "=== backup starting ===" is under 26 h old and a "=== backup finished" line follows it.
# Status: tested 12-09 on the live log (ok), a 2-day-old copy (stale) and a copy cut before "finished" (unfinished).
#
# Free-space floor (2026-12-19, ticket P1-BAK-vault-ssd-free-space-falling-fast): also fails when /mnt/vault has
# less than VAULT_MIN_FREE_G (default 100) GB free, so the same Kuma monitor alarms days before the SSD fills.
# WHY: free space fell 309G (12-14) -> 168G (12-19), about -28G/day, and nothing alarmed. The kopia-vault log said
# the Kopia repo was "79G": that number is du run as user server, which cannot enter the root-only 700 folders.
# Read as root (read-only container) the repo is 378G and gains 18-35G/day since 12-07; the nightly docker dump
# folders (3 days x 81-88G, root vault-backup) are the other big user. df counts everything, so df is what we check.
# Tested 2026-12-19 22:17 on the live SSD (168G free): floor 100 -> ok, floor 500 -> fails with the free-space line.
set -u
LOG="${VAULT_BACKUP_LOG:-/mnt/vault/backups/backup.log}"
MIN_FREE_G="${VAULT_MIN_FREE_G:-100}"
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
# df -BG prints e.g. "168G"; strip the unit. Empty (df failed) counts as a failure, not as "enough room".
free_g=$(df -BG --output=avail /mnt/vault 2>/dev/null | tail -1 | tr -dc '0-9')
if [ -z "$free_g" ] || [ "$free_g" -lt "$MIN_FREE_G" ]; then
  echo "$(date '+%F %R') vault-backup: run of $when finished, but /mnt/vault has only ${free_g:-?}G free (floor ${MIN_FREE_G}G)"; exit 1
fi
echo "$(date '+%F %R') vault-backup: run of $when finished (${free_g}G free on /mnt/vault)"
