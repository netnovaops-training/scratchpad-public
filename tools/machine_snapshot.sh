#!/usr/bin/env bash
# machine_snapshot.sh - one "before" copy of every script and config on the NUC and the Pi 5 (2026-11-19).
#
#   bash D:/scratchpad/tools/machine_snapshot.sh            make the snapshots now
#   bash D:/scratchpad/tools/machine_snapshot.sh --list     show what exists
#
# Why: Jason 2026-11-19: "a backup of every code first and a way to undo the files", before the site is
# copied into one repo and the cloud fixes are merged. The PC side is already covered by
# code_versions.py (full + --restore); this does the same job for the two Linux boxes.
#
# What it writes, for each machine:
#   on the machine:  ~/archive/<date>/code-snapshot-<date>_<HHMM>.tar.gz  (mode 600)
#   on the PC:       D:/Backups/code-versions/machines/<machine>_<date>_<HHMM>.tar.gz
# Inside: the home folder's code and config (files under 20 MB, no media, no .git), crontab.txt,
# and the readable system files (NUC: /usr/local/sbin readable scripts, /etc/cron.d; Pi: custom systemd
# units and /usr/local/sbin via sudo). Data folders (documents, media, manga, backups, ...) are left out:
# Kopia and the NAS hold those. ~/.ssh and ~/.secrets are left out on purpose (keys live in Proton Pass).
# The NUC's root-only files (vault-*) are NOT in here: the root export /usr/local/sbin/root-sbin-export
# covers them (run it with sudo).
#
# Undo: see machine_restore.sh (unpacks into a side folder first; never overwrites on its own).
# Rule: literal paths only, no rm of any variable path (memory: never-state-dependent-rm).
set -euo pipefail

STAMP="$(date +%Y-%m-%d_%H%M)"
DAY="${STAMP%_*}"
PC_OUT="/d/Backups/code-versions/machines"
NUC="server@100.64.0.10"
PI_JUMP="ssh -p 1143 jason@100.64.0.11"

# Folders under the home folder that hold data, not code. Shared by both machines (missing ones are fine).
PRUNE='.cache .npm .docker .local .ssh .secrets .vscode-server .cargo .rustup archive audio-restore backups
build documents drive frigate-media image-backups intake-unsorted garden-data languagetool-ngrams
library-data logs manga media paperless-data pi-backup recovery-20261115 restore-staging restore-tmp
scratchpad-data sprout-pals-backups actual-import-data actual-mcp-data git repos node_modules .git
__pycache__ .venv venv target site-data models .gradle .cargo-*'
# Data folders pruned by exact path (a plain name like "data" or "db" would also hit real code folders).
# First run 2026-11-19 18:28 was 2.0 GB; these were 1.9 GB of it (Loki chunks, feed history, Rust caches).
PRUNE_PATHS='./nuc-homelab/logging/data ./backlog-page/feed ./fixwork/_tmp ./garden-for-all/local/db'

# The remote half: runs on the machine itself, builds the tarball, prints its path.
remote_script() {
  cat <<'EOS'
set -euo pipefail
STAMP="$1"; DAY="${STAMP%_*}"; shift
PRUNE_PATHS="$1"; shift
PRUNE="$*"
OUT="$HOME/archive/$DAY"
mkdir -p "$OUT"
WORK="$(mktemp -d)"
crontab -l > "$WORK/crontab.txt" 2>/dev/null || echo "(no crontab)" > "$WORK/crontab.txt"
mkdir -p "$WORK/system"
if [ -d /usr/local/sbin ]; then
  for f in /usr/local/sbin/*; do [ -r "$f" ] && cp -p "$f" "$WORK/system/" 2>/dev/null || true; done
fi
[ -d /etc/cron.d ] && cp -rp /etc/cron.d "$WORK/system/cron.d" 2>/dev/null || true
if sudo -n true 2>/dev/null; then
  sudo cp -p /usr/local/sbin/* "$WORK/system/" 2>/dev/null || true
  mkdir -p "$WORK/system/systemd"
  for u in /etc/systemd/system/*.service /etc/systemd/system/*.timer; do
    [ -f "$u" ] && [ ! -L "$u" ] && sudo cp -p "$u" "$WORK/system/systemd/" 2>/dev/null || true
  done
  sudo chown -R "$(id -u):$(id -g)" "$WORK/system"
fi
ARGS=()
set -f   # keep .cargo-* as a pattern for find, not a shell glob
for d in $PRUNE; do ARGS+=(-name "$d" -o); done
for p in ${PRUNE_PATHS//,/ }; do ARGS+=(-path "$p" -o); done
set +f
cd "$HOME"
find . \( -type d \( "${ARGS[@]}" -false \) -prune \) -o \( -type f -size -20M \
  ! -iname '*.jpg' ! -iname '*.jpeg' ! -iname '*.png' ! -iname '*.gif' ! -iname '*.webp' ! -iname '*.heic' \
  ! -iname '*.mp4' ! -iname '*.mov' ! -iname '*.mkv' ! -iname '*.webm' ! -iname '*.mp3' ! -iname '*.wav' \
  ! -iname '*.pdf' ! -iname '*.epub' ! -iname '*.cbz' ! -iname '*.apk' ! -iname '*.zip' ! -iname '*.gz' \
  ! -iname '*.tar' ! -iname '*.pyc' ! -iname '*.onnx' ! -iname '*.gguf' ! -iname '*.bin' -print \) \
  > "$WORK/files.txt" 2> "$WORK/find-errors.txt" || true   # unreadable folders (db, .gradle) are expected
TAR="$OUT/code-snapshot-$STAMP.tar.gz"
( umask 077
  tar -czf "$TAR" -T "$WORK/files.txt" -C "$WORK" crontab.txt system files.txt 2>/dev/null || [ -s "$TAR" ] )
chmod 600 "$TAR"
echo "$TAR $(wc -l < "$WORK/files.txt") files $(du -h "$TAR" | cut -f1)"
# The mktemp folder is left in /tmp on purpose (cleared at reboot): no rm of a variable path.
EOS
}

if [ "${1:-}" = "--list" ]; then
  ls -la "$PC_OUT" 2>/dev/null || echo "none on the PC yet"
  exit 0
fi

mkdir -p "$PC_OUT"
echo "NUC: building..."
NUC_TAR=$(ssh "$NUC" "bash -s -- $STAMP ${PRUNE_PATHS// /,} $(set -f; echo $PRUNE)" < <(remote_script) | tail -1)
echo "  $NUC_TAR"
scp -q "$NUC:${NUC_TAR%% *}" "$PC_OUT/nuc_$STAMP.tar.gz"

echo "Pi 5: building..."
PI_TAR=$(ssh "$NUC" "$PI_JUMP 'bash -s -- $STAMP ${PRUNE_PATHS// /,} $(set -f; echo $PRUNE)'" < <(remote_script) | tail -1)
echo "  $PI_TAR"
ssh "$NUC" "$PI_JUMP 'cat ${PI_TAR%% *}'" > "$PC_OUT/pi5_$STAMP.tar.gz"

for f in "$PC_OUT/nuc_$STAMP.tar.gz" "$PC_OUT/pi5_$STAMP.tar.gz"; do
  tar -tzf "$f" > /dev/null && echo "OK  $f ($(du -h "$f" | cut -f1))" || { echo "BAD $f"; exit 1; }
done
