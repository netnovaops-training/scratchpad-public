#!/bin/bash
# backup-meta.sh - copy the NUC's out-of-home config into ~/.backup-meta so the
# 01:30 Kopia run (kopia-nuc.sh, mounts only /home/user) carries it to the NAS.
#
# Why (T0004 step 2, 2026-11-18 autopilot): step 1 found the NUC crontab
# (/var/spool/cron, not in home), the /etc/systemd/system units and the
# docker compose/container list were in NO backup. This job runs at 01:20,
# ten minutes before kopia-nuc.sh, and only READS system files.
#
# Secrets: the crontab may hold tokens in URLs, so ~/.backup-meta is mode 700
# and lives only inside the encrypted Kopia repos. Never copy it to the
# Scratchpad or git (step 3 is the separate, secret-free export).
#
# OUTCOME 2026-11-18: /usr/local/sbin/vault-backup is root-only (not readable
# as server), so it is listed in unreadable.txt instead of copied; saving it
# needs a root step (Jason or sudo cron) - noted on T0004. Solved 11-19 by root-sbin-export (below).
#
# Usage: backup-meta.sh            (NUC cron 01:20; no arguments; safe to run by hand any time)
#
# WHAT IT WRITES (~/.backup-meta, mode 700):
#   crontab-server.txt     the server user's crontab -l
#   crontab-root.txt       root's crontab, from root-sbin-export's sum-checked copy (since 11-21)
#   systemd-system/        readable *.service, *.timer, *.mount from /etc/systemd/system
#   usr-local-sbin/        readable /usr/local/sbin files + the root-only vault-* scripts (mode 0400)
#   docker-containers.tsv  name, image, status, compose file of every container
#   docker-volumes.txt     every docker volume name
#   unreadable.txt         anything it could not copy, one per line (0 lines = everything saved)
#
# VARIABLES
#   DEST       ~/.backup-meta, the output folder (HOME can be pointed at a temp folder for a test run)
#   STAMP      start time, printed in the "done" line of ~/backup-meta.log
#   SB_NEW     temp folder the usr-local-sbin copy is built in, then swapped in whole (no leftovers)
#   ROOT_COPY  /var/backups/root-sbin/current, root's copy (root-owned; group server may only read)
#   f, name    the file being copied and its bare name (loop variables)
#
# EXIT: always 0; problems are lines in unreadable.txt, and the "done" line counts them.
set -u
DEST="$HOME/.backup-meta"
mkdir -p "$DEST/systemd-system"
chmod 700 "$DEST"
STAMP=$(date '+%F %T')
: > "$DEST/unreadable.txt"

crontab -l > "$DEST/crontab-server.txt" 2>/dev/null || echo "crontab -l failed" >> "$DEST/unreadable.txt"

# 2026-11-19: usr-local-sbin is rebuilt fresh each run in a temp folder and swapped in at the end, so a
# file removed from /usr/local/sbin does not linger and no name is ever there twice. BEFORE: cp -p into
# the same folder every night, so old files piled up.
rm -rf "$DEST"/.usr-local-sbin.??????   # temp folders left by a crashed run (mktemp's 6 random characters)
SB_NEW=$(mktemp -d "$DEST/.usr-local-sbin.XXXXXX")
for f in /etc/systemd/system/*.service /etc/systemd/system/*.timer /etc/systemd/system/*.mount /usr/local/sbin/*; do
  [ -e "$f" ] || continue
  if [ -r "$f" ] && [ -f "$f" ]; then
    case "$f" in
      /usr/local/sbin/*) cp -p "$f" "$SB_NEW/" ;;
      *) cp -p "$f" "$DEST/systemd-system/" ;;
    esac
  else
    echo "$f" >> "$DEST/unreadable.txt"
  fi
done

# 2026-11-19 (T0004): the root-only vault-* scripts come from root's 01:10 copy (root-sbin-export), which
# root keeps in /var/backups/root-sbin (root-owned; group server may read). Taken only when every file
# matches root's SHA256SUMS, only regular files with a vault-* name, never through a symlink; copied
# without the exec bit. Each one taken is removed from unreadable.txt.
ROOT_COPY=/var/backups/root-sbin/current
if [ -f "$ROOT_COPY/SHA256SUMS" ]; then
  if (cd "$ROOT_COPY" && sha256sum --quiet --strict -c SHA256SUMS); then
    for f in "$ROOT_COPY"/vault-*; do
      name=${f##*/}
      [[ $name =~ ^vault-[A-Za-z0-9._-]{1,64}$ ]] || continue
      [ -f "$f" ] && [ ! -L "$f" ] || continue
      cp "$f" "$SB_NEW/$name" && chmod 0400 "$SB_NEW/$name"
      grep -vxF "/usr/local/sbin/$name" "$DEST/unreadable.txt" > "$DEST/.unreadable.tmp" || true
      mv -f "$DEST/.unreadable.tmp" "$DEST/unreadable.txt"
    done
    # T0004 (2026-11-21): root's crontab (root-sbin-export writes it since 11-21; it was saved nowhere, and
    # on 11-19 its vault-backup + vault-camera-sync lines were lost unnoticed). Same sums check as above.
    if [ -f "$ROOT_COPY/crontab-root.txt" ] && [ ! -L "$ROOT_COPY/crontab-root.txt" ]; then
      # install, not cp: the copy is made 0400, and from the 2nd night a plain cp cannot overwrite a 0400 file
      # (Permission denied, tested 11-21); install replaces the file and sets the mode in one step.
      if ! install -m 0400 "$ROOT_COPY/crontab-root.txt" "$DEST/crontab-root.txt"; then
        echo "root crontab copy could not be saved" >> "$DEST/unreadable.txt"
      fi
    else
      echo "root crontab copy missing ($ROOT_COPY/crontab-root.txt)" >> "$DEST/unreadable.txt"
    fi
  else
    echo "root-sbin copy FAILED its SHA256SUMS check" >> "$DEST/unreadable.txt"
  fi
fi
rm -rf "$DEST/.usr-local-sbin.old"
[ -d "$DEST/usr-local-sbin" ] && mv "$DEST/usr-local-sbin" "$DEST/.usr-local-sbin.old"
mv "$SB_NEW" "$DEST/usr-local-sbin" && rm -rf "$DEST/.usr-local-sbin.old"

# Container list with images and compose project, so a rebuild knows what ran.
docker ps -a --format '{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Label "com.docker.compose.project.config_files"}}' \
  > "$DEST/docker-containers.tsv" 2>/dev/null || echo "docker ps failed" >> "$DEST/unreadable.txt"
docker volume ls --format '{{.Name}}' > "$DEST/docker-volumes.txt" 2>/dev/null

echo "$STAMP backup-meta done: $(ls "$DEST/systemd-system" | wc -l) units, $(wc -l < "$DEST/unreadable.txt") unreadable"
