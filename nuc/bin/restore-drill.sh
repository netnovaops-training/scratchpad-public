#!/usr/bin/env bash
# restore-drill.sh - monthly proof that the NUC backups can actually be restored (T0004 step 4).
#
# WHAT: from the newest NAS Kopia snapshots (the repo kopia-nuc.sh writes, \\192.168.1.68\Computer backup)
# restore into a RAM-only temp folder:
#   - 3 random ordinary files from the home snapshot (server@nuc:/data/home-server)
#   - 1 random secret file from ~/.secrets (same snapshot)
#   - 1 database dump from the docker-dumps snapshot (server@nuc:/data/vault-docker-latest, T0004 step 2)
# and compare each byte for byte (sha256) with the live file. The database dump is also tested as a
# usable dump: gzip -t, and its last lines must hold mysqldump's "Dump completed" (MariaDB) or "dump complete" (Postgres) marker (the 11-17
# review asked for one database in the drill, because a torn dump only shows up at restore time).
# Only files NOT changed since the snapshot started are picked, so a mismatch means a bad backup,
# not a file that was edited later.
#
# OUTPUT: one line per run in ~/restore-drill.log (names + OK/MISMATCH, never file contents or hashes
# of secret files). On any failure it also writes ~/restore-drill.alert, which nuc_alert_mail.py
# (cron 05:20) emails to Jason and then trashes. Jason 11-18: "only send emails when there's a failure",
# so a passing drill sends nothing (the item's "email the result" was read that way; see T0004 Answer).
#
# SAFETY: temp folder is the FIXED path /dev/shm/restore-drill (tmpfs: RAM only, gone at reboot), mode 700;
# cleaned with trash-put, never rm on a variable path. The Kopia password is read from Proton Pass at run
# time (same item as kopia-nuc.sh) and never printed. Restores run in the same throwaway caddy:latest
# container kopia-nuc.sh uses (the server user has no NAS mount of its own).
# Usage: restore-drill.sh            (cron: 40 3 1 * *, after the 01:30 backup and 02:15 vault copy)
# OUTCOME: (2026-11-18 autopilot) first version; see the T0004 Review line for the first test run.
#
# T0080 (2026-11-21): BEFORE, only the NAS repo was ever restored, and nothing read either repo back between
# drills (Kopia's own maintenance checks the index, not the files). NOW:
#   restore-drill.sh                   NAS repo drill (as before; cron 40 3 1 * *)
#   restore-drill.sh --repo ssd        the same drill against the NUC USB-SSD repo (kopia-vault.sh); there the
#                                      home source is server@nuc:/home/user and the dumps source is the whole
#                                      /mnt/vault/backups/docker folder (one sub-folder per day)
#   restore-drill.sh --verify [--repo ssd]   weekly: `kopia snapshot verify --verify-files-percent=5
#                                      --max-errors=0` reads a random 5% of the stored files back (different
#                                      files each week); PASS/FAIL line in the same log, FAIL -> same alert
#
# VARIABLES
#   REPO_KIND  nas (default) or ssd, from --repo      MODE  drill (default) or verify, from --verify
#   CFG        Kopia config folder of that repo (kopia-nuc or kopia-vault)
#   SSD_REPO   /mnt/vault/backups/kopia-nuc-repo (only for ssd)
#   STAGE      /dev/shm/restore-drill, RAM-only restore folder (fixed path; trash-put, never rm)
#   LOG, ALERT ~/restore-drill.log (every run), ~/restore-drill.alert (failures; mailed 05:20)
#   DUMPS      /mnt/vault/backups/docker, the live dumps the restored dump is compared with
#   HOME_SRC, DOCK_SRC   the snapshot sources for the home folder and the docker dumps in that repo
#   KOPIA_PASSWORD       from Proton Pass at run time, exported only for `docker run -e`; never printed
#   RESULTS, FAILS       check lines and failure count; PICK, SECRET, DB: the files chosen at random
set -euo pipefail
REPO_KIND=nas
MODE=drill
while [ $# -gt 0 ]; do
  case "$1" in
    --repo) REPO_KIND="${2:-}"; shift 2 ;;
    --verify) MODE=verify; shift ;;
    *) echo "usage: restore-drill.sh [--repo nas|ssd] [--verify]" >&2; exit 2 ;;
  esac
done
STAGE=/dev/shm/restore-drill
LOG="${RESTORE_DRILL_LOG:-/home/user/restore-drill.log}"       # env overrides: test runs only
ALERT="${RESTORE_DRILL_ALERT:-/home/user/restore-drill.alert}"
DUMPS=/mnt/vault/backups/docker
UIDGID="$(id -u):$(id -g)"
SSD_REPO=/mnt/vault/backups/kopia-nuc-repo
case "$REPO_KIND" in
  nas) CFG=/home/user/.config/kopia-nuc
       HOME_SRC=server@nuc:/data/home-server; DOCK_SRC=server@nuc:/data/vault-docker-latest ;;
  ssd) CFG=/home/user/.config/kopia-vault
       HOME_SRC=server@nuc:/home/user; DOCK_SRC=server@nuc:/mnt/vault/backups/docker
       mountpoint -q /mnt/vault || { echo "[$(date '+%F %T')] restore drill (ssd): /mnt/vault not mounted" | tee -a "$LOG" >> "$ALERT"; exit 1; } ;;
  *) echo "unknown --repo $REPO_KIND (nas or ssd)" >&2; exit 2 ;;
esac

KOPIA_PASSWORD="$(/home/user/bin/pass item view --vault-name "Keys" --item-title "KapiaUi repository" --field password)"
export KOPIA_PASSWORD

if [ -e /dev/shm/restore-drill ]; then trash-put /dev/shm/restore-drill; fi
mkdir -m 700 "$STAGE"

# Same throwaway caddy:latest container as kopia-nuc.sh / kopia-vault.sh. The NAS repo is reached through the
# docker volume nas_computer_backup at /repo (config /cfg); the SSD repo through its real paths, exactly as
# kopia-vault.sh mounts them, because its repository.config names those paths.
k() {
  if [ "$REPO_KIND" = ssd ]; then
    docker run --rm -e KOPIA_PASSWORD -e KOPIA_CHECK_FOR_UPDATES=false \
      -v /usr/bin/kopia:/kopia:ro -v "$CFG":"$CFG" -v "$SSD_REPO":"$SSD_REPO" -v "$STAGE":/restore \
      --entrypoint /kopia caddy:latest --config-file="$CFG/repository.config" --log-dir="$CFG/logs" "$@"
  else
    docker run --rm -e KOPIA_PASSWORD -e KOPIA_CHECK_FOR_UPDATES=false \
      -v /usr/bin/kopia:/kopia:ro -v nas_computer_backup:/repo -v "$CFG":/cfg -v "$STAGE":/restore \
      --entrypoint /kopia caddy:latest \
      --config-file=/cfg/repository.config --log-dir=/cfg/logs "$@"
  fi
}

if [ "$MODE" = verify ]; then
  # read a random 5% of the stored files back; any error = FAIL (exit code of kopia)
  # Only the NUC's own sources: the NAS repo also holds every PC KopiaUI snapshot, and 5% of everything did
  # not finish in 25 minutes (OUTCOME 2026-11-21 first NAS test). The PC's snapshots are the PC's to check.
  SRCS=(--sources="$HOME_SRC" --sources="$DOCK_SRC")
  [ "$REPO_KIND" = ssd ] && SRCS+=(--sources=server@nuc:/mnt/vault/backups/household)
  if k snapshot verify "${SRCS[@]}" --verify-files-percent=5 --max-errors=0 --parallel=4 >/dev/null 2>"$STAGE/verify.err"; then
    LINE="[$(date '+%F %T')] verify ($REPO_KIND): PASS (5% of files read back, 0 errors)"
  else
    LINE="[$(date '+%F %T')] verify ($REPO_KIND): FAIL ($(tail -n 1 "$STAGE/verify.err" | cut -c1-200))"
    printf 'Weekly Kopia verify FAILED on the %s repo.\n%s\nScript: ~/bin/restore-drill.sh --verify (T0080)\n' \
      "$REPO_KIND" "$LINE" >> "$ALERT"
  fi
  trash-put /dev/shm/restore-drill
  echo "$LINE" >> "$LOG"; echo "$LINE"
  case "$LINE" in *PASS*) exit 0 ;; *) exit 1 ;; esac
fi

# newest snapshot of a source -> "rootObject startEpoch description"
latest() {
  k snapshot list "$1" --json | python3 -c '
import json, sys, datetime
s = json.load(sys.stdin)[-1]
t = datetime.datetime.fromisoformat(s["startTime"][:26].rstrip("Z") + "+00:00")
print(s["rootEntry"]["obj"], int(t.timestamp()), s.get("description", "").replace(" ", "_"))'
}

RESULTS=()
FAILS=0
note() { RESULTS+=("$1"); case "$1" in *": OK") ;; *) FAILS=$((FAILS+1));; esac; }

# restore one path from a snapshot root, then compare with the live copy.
# $1 root object, $2 path inside the snapshot, $3 live file, $4 label, $5 "secret" to hide details
check() {
  local n="f$((${#RESULTS[@]}+1))"
  if ! k snapshot restore "$1/$2" "/restore/$n" >/dev/null 2>&1; then note "$4 $2: RESTORE FAILED"; return; fi
  # the container restores as root; hand the file to server so it can be read and trashed
  docker run --rm -v "$STAGE":/restore --entrypoint chown caddy:latest -R "$UIDGID" /restore
  if [ "$(sha256sum < "$STAGE/$n")" = "$(sha256sum < "$3")" ]; then note "$4 $2: OK"
  else note "$4 $2: MISMATCH"; fi
  RESTORED="$STAGE/$n"
}

read -r HOME_ROOT HOME_T _ < <(latest "$HOME_SRC")
# Kopia skips any folder holding a CACHEDIR.TAG (cargo registries, some build caches) on purpose, so files in
# them are never in a snapshot. OUTCOME 2026-11-21 (T0080): the drill picked .cargo/registry and cargo-reg files
# on both repos and reported RESTORE FAILED; the 6/6 pass on 11-18 was luck. Drop those paths before picking.
mapfile -t CACHED < <(cd /home/user && find . -name CACHEDIR.TAG -printf '%h/\n' 2>/dev/null)
skip_cachedirs() { if [ ${#CACHED[@]} -eq 0 ]; then cat; else grep -v -F -f <(printf '%s\n' "${CACHED[@]}"); fi; }
# ordinary files: same ignore list as kopia-nuc.sh setup, plus .secrets (tested separately) and the trash
mapfile -t PICK < <(cd /home/user && find . \
  \( -name node_modules -o -name target -o -name .cache -o -name __pycache__ -o -path ./frigate-media \
     -o -path ./deps-job -o -path ./build -o -path ./_retired-garden-2026-10-25 \
     -o -path ./nuc-homelab/logging/data -o -path ./restore-staging -o -path ./.secrets \
     -o -path ./.local/share/Trash \) -prune -o \
  -type f -readable ! -name '*.log' -size +1k -size -20M ! -newermt "@$HOME_T" -print 2>/dev/null \
  | skip_cachedirs | shuf -n 3)
for f in "${PICK[@]}"; do check "$HOME_ROOT" "${f#./}" "/home/user/${f#./}" file; done

# *.log is skipped by both backup policies (kopia-nuc.sh setup), so never pick one (11-21: pass-relogin.log failed)
SECRET=$(cd /home/user && find ./.secrets -type f -readable ! -name '*.log' ! -newermt "@$HOME_T" 2>/dev/null | shuf -n 1)
if [ -n "$SECRET" ]; then check "$HOME_ROOT" "${SECRET#./}" "/home/user/${SECRET#./}" secret
else note "secret: NONE PICKABLE"; fi

read -r DOCK_ROOT _ DOCK_DESC < <(latest "$DOCK_SRC")
# Both repos snapshot ONE day folder per night under a fixed source name, so the snapshot root IS that day's
# folder; the description ends with its date ("docker dumps YYYY-MM-DD" NAS, "nightly copy YYYY-MM-DD" SSD).
# OUTCOME 2026-11-21: first SSD try assumed the whole dumps folder was the root ("<day>/db-...") -> RESTORE FAILED.
DAY="${DOCK_DESC##*_}"
INSIDE=""
DB=$(cd "$DUMPS/$DAY" 2>/dev/null && find . -maxdepth 1 \( -name 'db-*.sql.gz' -o -name 'db-*.sql' \) | shuf -n 1 || true)
if [ -n "$DAY" ] && [ -n "$DB" ]; then
  RESTORED=""
  check "$DOCK_ROOT" "$INSIDE${DB#./}" "$DUMPS/$DAY/${DB#./}" "db($DAY)"
  if [ -n "$RESTORED" ]; then
    # 2026-11-20 (T0937): dumps are plain .sql from now on (Kopia compresses them); old ones are .sql.gz.
    # 2026-11-21 (T0080): decide by the DUMP's name ($DB), not the restored copy's: restores are saved as f1, f2..
    # with no extension, so the 11-20 check read every .gz dump as plain text and reported "BROKEN" (the live
    # dumps all end with "dump complete"; checked 11-17..11-19).
    if { case "$DB" in *.gz) gzip -t "$RESTORED" 2>/dev/null && zcat "$RESTORED";; *) cat "$RESTORED";; esac; } \
         | tail -n 3 | grep -qiE "dump complete"; then
      note "db dump readable: OK"
    else note "db dump readable: BROKEN"; fi
  fi
else
  note "db: NO DUMP for $DAY in $DUMPS (live folder rotated away?)"
fi

trash-put /dev/shm/restore-drill
LINE="[$(date '+%F %T')] restore drill ($REPO_KIND): $((${#RESULTS[@]}-FAILS))/${#RESULTS[@]} OK | $(IFS='|'; echo "${RESULTS[*]}")"
echo "$LINE" >> "$LOG"
echo "$LINE"
if [ "$FAILS" -gt 0 ]; then
  printf 'Monthly restore drill FAILED %s of %s checks (%s repo).\n%s\nScript: ~/bin/restore-drill.sh (T0004, T0080)\n' \
    "$FAILS" "${#RESULTS[@]}" "$REPO_KIND" "$LINE" >> "$ALERT"
  exit 1
fi
