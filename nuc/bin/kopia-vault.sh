#!/usr/bin/env bash
# kopia-vault.sh - second, local backup of the NUC's home folder onto the NUC's own USB SSD (/mnt/vault, 1 TB,
# sda1), in its own Kopia repository at /mnt/vault/backups/kopia-nuc-repo. Jason 2026-11-16: "use [the NUC SSD] as the backup".
#
# WHY TWO: kopia-nuc.sh (01:30) already sends the home folder to the NAS repo. This copy is on a different disk in
# the same box: fast to restore from, works when the NAS is off, and survives a wipe of the system disk (the 11-15
# `rm -rf $OLDPWD` would have been a 1-minute restore). It does NOT survive losing the whole NUC: the NAS copy does.
# ~/pi-backup (the Pi pulled nightly at 01:00) is inside the home folder, so the Pi gets both copies too.
#
# HOW: the NUC's own /usr/bin/kopia (0.23.1) runs directly as server (no Docker needed: the SSD is a local disk).
# PASSWORD: the same repository password as the NAS/PC repo (Proton Pass "Keys" / "KapiaUi repository", field
# password; Jason 11-15: same password everywhere), read at run time into KOPIA_PASSWORD, never printed.
# Usage: kopia-vault.sh setup   (once: create repo + rules)  |  kopia-vault.sh   (snapshot; cron nightly 02:15)
set -euo pipefail
REPO=/mnt/vault/backups/kopia-nuc-repo
CFG=/home/user/.config/kopia-vault
LOG=/home/user/kopia-vault.log
mkdir -p -m 700 "$CFG"
mountpoint -q /mnt/vault || { echo "[$(date '+%F %T')] /mnt/vault not mounted; skipped" >> "$LOG"; exit 1; }
KOPIA_PASSWORD="$(/home/user/bin/pass item view --vault-name "Keys" --item-title "KapiaUi repository" --field password)"
export KOPIA_PASSWORD KOPIA_CHECK_FOR_UPDATES=false
# Runs inside a throwaway container as root (same trick as kopia-nuc.sh). Tried 11-16 as plain `server` first:
# snapshot made, but 21 app database folders (e.g. garden-for-all/local/db, owned by container users) were
# "permission denied". Same paths are mounted at the same places, so the snapshot source stays /home/user.
k() {
  docker run --rm -e KOPIA_PASSWORD -e KOPIA_CHECK_FOR_UPDATES=false \
    -v /usr/bin/kopia:/kopia:ro -v "$CFG":"$CFG" -v "$REPO":"$REPO" -v /home/user:/home/user:ro \
    --entrypoint /kopia caddy:latest --config-file="$CFG/repository.config" --log-dir="$CFG/logs" "$@"
}

if [ "${1:-}" = setup ]; then
  mkdir -p "$REPO"
  if [ -e "$REPO/kopia.repository.f" ]; then
    k repository connect filesystem --path="$REPO" --cache-directory="$CFG/cache" --override-hostname=nuc --override-username=server
  else
    k repository create filesystem --path="$REPO" --cache-directory="$CFG/cache" --override-hostname=nuc --override-username=server
  fi
  # same skips as the NAS copy (kopia-nuc.sh), plus nothing else
  k policy set /home/user \
    --add-ignore 'node_modules' --add-ignore 'target' --add-ignore '.cache' --add-ignore '__pycache__' \
    --add-ignore '/frigate-media' --add-ignore '/deps-job' --add-ignore '/build' \
    --add-ignore '/_retired-garden-2026-10-25' --add-ignore '/nuc-homelab/logging/data' \
    --add-ignore '/restore-staging' --add-ignore '*.log'
  # keep: 14 daily, 8 weekly, 12 monthly (Kopia's own maintenance trims the rest)
  k policy set /home/user --keep-latest 14 --keep-daily 14 --keep-weekly 8 --keep-monthly 12 --keep-annual 2
  exit 0
fi
# Hand use (T0012, 2026-11-18): ~/bin/kopia-vault.sh k <kopia command>, e.g. k snapshot list /home/user; k ls -l <id>/nuc-homelab/auth-data
if [ "${1:-}" = k ]; then shift; k "$@"; exit $?; fi
# Hand restore (P2-BAK-restoring-ssd-repo-plain-kopia-fails, 2026-12-10 autopilot):
#   ~/bin/kopia-vault.sh restore <snapshot-id>[/path/inside] <empty target folder>
#   e.g. kopia-vault.sh restore 686fd81cc2c6475144966afd0bb06bbb/nuc-homelab/tickets /dev/shm/r1
# WHY: plain `kopia` as server fails on this repo with "open .../cache/metadata/f8: permission denied" (the nightly
# job runs kopia as root in a container, so the cache is root's). The `k` wrapper above works for list/ls, but it
# mounts /home/user READ-ONLY, so a restore target there failed too. This runs the same root container with only the
# target folder mounted writable. Owners come back as they were in the snapshot (root restores them), which is what a
# disaster restore of app database folders needs. Refuses a target that exists and is not empty (never overwrites).
# v2 same day: v1 made the target folder first and mounted it, so restoring ONE file failed with "open <target>: is
# a directory". Now the target's parent folder is mounted and Kopia creates the file or folder itself.
# Find ids: kopia-vault.sh k snapshot list /home/user   (newest last)
if [ "${1:-}" = restore ]; then
  [ $# -eq 3 ] || { echo "usage: kopia-vault.sh restore <snapshot-id>[/path] <empty target folder>" >&2; exit 2; }
  src="$2"; dst="$(realpath -m "$3")"
  if [ -e "$dst" ] && [ -n "$(ls -A "$dst" 2>/dev/null)" ]; then echo "refusing: $dst is not empty" >&2; exit 2; fi
  par="$(dirname "$dst")"; [ -d "$par" ] || { echo "no such folder: $par" >&2; exit 2; }
  docker run --rm -e KOPIA_PASSWORD -e KOPIA_CHECK_FOR_UPDATES=false \
    -v /usr/bin/kopia:/kopia:ro -v "$CFG":"$CFG" -v "$REPO":"$REPO":ro -v "$par":"$par" \
    --entrypoint /kopia caddy:latest --config-file="$CFG/repository.config" --log-dir="$CFG/logs" \
    restore "$src" "$dst"
  exit $?
fi
fail=0
k snapshot create /home/user --description "nightly $(date +%F)" || fail=1

# The newest dated full copy from each nightly copy job, as a new version of its parent folder (2026-11-16:
# Jason approved moving these copies into Kopia; the jobs themselves now keep only 3 days, Kopia keeps history).
#   docker/    root's /usr/local/sbin/vault-backup (00:01)   household/  the PC's ai-stack/files-backup.sh
for parent in /mnt/vault/backups/docker /mnt/vault/backups/household; do
  latest="$(ls -1d "$parent"/20* 2>/dev/null | sort | tail -1)"
  [ -n "$latest" ] || { echo "no dated copy in $parent"; fail=1; continue; }
  docker run --rm -e KOPIA_PASSWORD -e KOPIA_CHECK_FOR_UPDATES=false \
    -v /usr/bin/kopia:/kopia:ro -v "$CFG":"$CFG" -v /mnt/vault/backups:/mnt/vault/backups:ro -v "$REPO":"$REPO" \
    --entrypoint /kopia caddy:latest --config-file="$CFG/repository.config" --log-dir="$CFG/logs" \
    snapshot create "$latest" --override-source="server@nuc:$parent" --description "nightly copy $(basename "$latest")" \
    || fail=1
done

if [ "$fail" = 1 ]; then
  echo "[$(date '+%F %T')] kopia vault snapshot had ERRORS (see above)" >> "$LOG"; exit 1
fi
echo "[$(date '+%F %T')] kopia vault snapshot done ($(du -sh "$REPO" 2>/dev/null | cut -f1) on SSD, $(df -h --output=avail /mnt/vault | tail -1 | tr -d ' ') free)" >> "$LOG"
