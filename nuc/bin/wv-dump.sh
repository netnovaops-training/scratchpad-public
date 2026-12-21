#!/usr/bin/env bash
# wv-dump.sh - nightly consistent dumps of the two weather-validation MariaDB databases (T0009, 2026-11-18).
#
# Why: root's /usr/local/sbin/vault-backup dumps MariaDB containers with MARIADB_ROOT_PASSWORD, but
# wv-reference-db and wv-forecast-db only set MARIADB_ROOT_PASSWORD_FILE, so every night since at least 11-16
# it failed with "1045 Access denied ... (using password: NO)" and only a live (possibly torn) volume tar was kept.
# This script runs as server (docker group, no sudo needed), reads the password from the _FILE inside the
# container (the secret never leaves the container or touches a log), and writes
# ~/backups/db/<date>/db-<container>.sql.gz. Kopia's 01:30 NUC snapshot then carries it to the NAS.
# Keeps 14 dated folders; older ones go to the 30-day trash (trash-put), never a hard delete.
# The root script gets the same _FILE fix later (todo-code/T0009.md, needs Jason's sudo); then this can retire.
#
# OUTCOME 2026-11-18: see the T0009 Review line (test run sizes, gzip -t, restore check).
set -uo pipefail

OUT_ROOT="${WV_DUMP_OUT:-$HOME/backups/db}"   # WV_DUMP_OUT: a test run writes elsewhere (T0949)
DAY="$(date +%F)"
OUT="$OUT_ROOT/$DAY"
LOG="$OUT_ROOT/wv-dump.log"
KEEP=14
mkdir -p "$OUT"

log() { printf '[%s] %s\n' "$(date '+%F %T')" "$*" >> "$LOG"; }

rc=0
for c in wv-reference-db wv-forecast-db; do
    f="$OUT/db-$c.sql.gz"
    if ! docker inspect -f '{{.State.Running}}' "$c" 2>/dev/null | grep -q true; then
        log "SKIP $c: not running"; rc=1; continue
    fi
    # --single-transaction: consistent InnoDB snapshot without locking the logger out.
    # T0949 (2026-11-22): the password goes in as MYSQL_PWD (environment), not -p<value>: a command line is readable
    # by every local user (ps, /proc/<pid>/cmdline); an environment only by the same user or root. Tested: ps during
    # a dump shows no password; the dump is the same size as the night before and gzip -t passes.
    if docker exec "$c" sh -c 'PW="${MARIADB_ROOT_PASSWORD:-}"
            if [ -z "$PW" ] && [ -r "${MARIADB_ROOT_PASSWORD_FILE:-}" ]; then PW="$(cat "$MARIADB_ROOT_PASSWORD_FILE")"; fi
            export MYSQL_PWD="$PW"; exec mariadb-dump --all-databases --single-transaction --routines --events -uroot' 2>>"$LOG" \
        | gzip -6 > "$f.part" && gzip -t "$f.part" && [ "$(stat -c %s "$f.part")" -gt 1024 ]; then
        mv "$f.part" "$f"
        log "OK $c $(stat -c %s "$f") bytes"
    else
        mv "$f.part" "$f.failed" 2>/dev/null
        log "ERROR $c dump failed"; rc=1
    fi
done

# rotation: keep the newest $KEEP dated folders
ls -1d "$OUT_ROOT"/20??-??-?? 2>/dev/null | sort | head -n -"$KEEP" | while read -r old; do
    trash-put -- "$old" && log "trashed old $old"
done
exit $rc
