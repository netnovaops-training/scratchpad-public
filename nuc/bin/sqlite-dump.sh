#!/usr/bin/env bash
# sqlite-dump.sh - nightly CONSISTENT copies of every live SQLite database on the NUC (T0010, 2026-11-18).
#
# Why: root's /usr/local/sbin/vault-backup tars each Docker volume while the app runs (vault-backup.sh line 167)
# and its safe-SQLite step only matches *.db under ~/nuc-homelab (line 194). So the Gitea, Paperless, Uptime
# Kuma (WAL mode: kuma.db + -wal + -shm), Homebox, Kavita, Shlink ... databases inside volumes, and Actual's
# *.sqlite files on the host, only ever got a live tar, which can be a torn, unopenable copy. That script is
# root-only (needs Jason's sudo to change), so this runs beside it as server (docker group, no sudo).
#
# How, per database: one throwaway keinos/sqlite3 container (image already on the NUC) mounts the volume or
# host folder, runs AS THE DATABASE FILE'S OWNER (so any -wal/-shm file sqlite has to create keeps the owner the
# app expects; running as root could leave root-owned -shm files and lock the app out), does sqlite's online
# ".backup" into the container's own /tmp, checks the copy with PRAGMA integrity_check (must print exactly
# "ok"), and streams it out gzipped. The temp copy dies with the container (--rm): nothing to clean up, nothing
# owned by another user left in ~/backups. The volume is mounted read-write on purpose: a WAL database cannot be
# opened safely from a read-only mount.
#
# Output: ~/backups/sqlite/<YYYY-MM-DD>/<name>.db.gz (+ sqlite-dump.log, last-ok). Kopia's 01:30 NUC snapshot
# (~/bin/kopia-nuc.sh, whole home) carries it to the NAS. Keeps 14 dated folders; older ones go to the 30-day
# trash (trash-put), never a hard delete. Runs at 23:40, before vault-backup (00:01) and Kopia (01:30).
# Exit code: 0 only when every database dumped and checked ok; any failure is an ERROR line in the log.
#
# Restore one: gunzip -k gitea.db.gz, stop the app, copy it over the live file (back that up first), start.
# Not covered here (separate items): Paperless document_exporter for the media files (T0132); Postgres/MariaDB
# containers (vault-backup dumps those; the two weather DBs are wv-dump.sh, T0009).
#
# OUTCOME 2026-11-18: see the T0010 Review line (first run: per-database sizes, integrity ok, PC open test).
set -uo pipefail

OUT_ROOT="$HOME/backups/sqlite"
DAY="$(date +%F)"
OUT="$OUT_ROOT/$DAY"
LOG="$OUT_ROOT/sqlite-dump.log"
KEEP=14
IMAGE="keinos/sqlite3"
mkdir -p "$OUT"
chmod 700 "$OUT_ROOT"   # these hold password hashes and tokens (gitea.db, account.sqlite): owner only

log() { printf '[%s] %s\n' "$(date '+%F %T')" "$*" >> "$LOG"; }

# One run at a time (a slow Paperless copy must not overlap tomorrow's run).
exec 9>"$OUT_ROOT/.lock"
flock -n 9 || { log "SKIP: previous run still holds the lock"; exit 1; }

# name | source (Docker volume name, or an absolute host folder) | file inside it.
# Found 2026-11-18 by scanning every non-NAS, non-cache volume for the "SQLite format" header.
# Left out on purpose: kuma.db.bak-20261104-cleanup (static old copy, the tar keeps it), kavita cache.db and
# paperless celerybeat-schedule.db (rebuilt by the app), gfa-reg's sqlx test db (a crate's test fixture).
DBS=(
  "gitea|nuc-homelab_gitea_data|gitea/gitea.db"
  "paperless|nuc-homelab_paperless_data|db.sqlite3"
  "uptime-kuma|nuc-homelab_uptime_kuma_data|kuma.db"
  "homebox|nuc-homelab_homebox_data|homebox.db"
  "kavita|nuc-homelab_kavita_config|kavita.db"
  "shlink|nuc-homelab_shlink_data|database.sqlite"
  "jellyfin|nuc-homelab_jellyfin_config|data/jellyfin.db"
  "jellyfin-playback|nuc-homelab_jellyfin_config|data/playback_reporting.db"
  "owncast|nuc-homelab_owncast_data|owncast.db"
  "study|nuc-homelab_study_data|study.db"
  "find-shares|nuc-homelab_find_shares|shares.db"
  "sprout-pals|sprout_pals_data|sprout.db"
  "actual-account|$HOME/nuc-homelab/actual-data/server-files|account.sqlite"
)
# Actual keeps one group-<id>.sqlite per budget file; the id is not fixed, so list them at run time.
for f in "$HOME"/nuc-homelab/actual-data/user-files/group-*.sqlite; do
  [ -e "$f" ] && DBS+=("actual-$(basename "$f" .sqlite)|$HOME/nuc-homelab/actual-data/user-files|$(basename "$f")")
done

rc=0; ok=0
for entry in "${DBS[@]}"; do
  IFS='|' read -r name src file <<< "$entry"
  dst="$OUT/$name.db.gz"
  # Owner uid:gid of the live file, read from inside the mount (volume folders are root-only on the host).
  owner="$(docker run --rm -v "$src":/src:ro --entrypoint stat "$IMAGE" -c '%u:%g' "/src/$file" 2>/dev/null)"
  if [ -z "$owner" ]; then
    log "ERROR $name: $file not found in $src"; rc=1; continue
  fi
  # The file's owner must also be able to write its folder (sqlite creates -shm/-journal there).
  # OUTCOME 2026-11-18 first run: kavita.db (uid 1000 in a 1001-owned folder) and study.db (uid 1000 in a
  # root-owned folder) failed "attempt to write a readonly database"; both apps run as root, so the folder owner
  # is the user that can really create those files. Then run as the folder owner instead.
  dir="$(dirname "/src/$file")"
  # (test -w only reads permissions; nothing is written. A :ro mount would always say "not writable".)
  if ! docker run --rm --user "$owner" -v "$src":/src --entrypoint test "$IMAGE" -w "$dir" 2>/dev/null; then
    owner="$(docker run --rm -v "$src":/src:ro --entrypoint stat "$IMAGE" -c '%u:%g' "$dir" 2>/dev/null)"
  fi
  # .timeout: wait up to 30 s if the app holds a write lock instead of failing at once.
  if docker run --rm --user "$owner" -e F="$file" -v "$src":/src --entrypoint sh "$IMAGE" -c '
        set -e
        sqlite3 "/src/$F" ".timeout 30000" ".backup /tmp/out.db"
        r="$(sqlite3 /tmp/out.db "PRAGMA integrity_check;")"
        [ "$r" = ok ] || { echo "integrity_check: $r" | head -c 300 >&2; exit 3; }
        gzip -6 -c /tmp/out.db' > "$dst.part" 2>>"$LOG" \
     && gzip -t "$dst.part" && [ "$(stat -c %s "$dst.part")" -gt 100 ]; then
    mv "$dst.part" "$dst"
    [ -e "$dst.failed" ] && trash-put -- "$dst.failed"   # an earlier failed try the same day
    log "OK $name $(stat -c %s "$dst") bytes gz (owner $owner)"
    ok=$((ok + 1))
  else
    mv "$dst.part" "$dst.failed" 2>/dev/null
    log "ERROR $name: backup or integrity check failed"; rc=1
  fi
done
log "run done: $ok of ${#DBS[@]} ok"
[ "$rc" -eq 0 ] && date '+%F %T' > "$OUT_ROOT/last-ok"

# Rotation: keep the newest $KEEP dated folders; older ones to the 30-day trash.
ls -1d "$OUT_ROOT"/20??-??-?? 2>/dev/null | sort | head -n -"$KEEP" | while read -r old; do
  trash-put -- "$old" && log "trashed old $old"
done
exit $rc
