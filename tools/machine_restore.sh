#!/usr/bin/env bash
# machine_restore.sh - the undo for machine_snapshot.sh (2026-11-19). Run ON the NUC or the Pi.
#
#   bash machine_restore.sh ~/archive/2026-11-19/code-snapshot-2026-11-19_1832.tar.gz
#       step 1: unpack the snapshot into ~/restore-<stamp>/ (a side folder) and list every file that
#               differs from what is in the home folder now. Changes nothing in the home folder.
#   bash machine_restore.sh <snapshot> --put nuc-homelab/intake/app.py [more paths...]
#       step 2: put those files back. The current copy of each is saved first as <file>.before-restore-<time>.
#
# Why: Jason 2026-11-19 asked for "a way to undo the files" before merging the cloud fixes. Restoring
# everything at once could also roll back good work done after the snapshot, so the undo is per file:
# look at the list, then put back only what broke.
# PC side: python D:/scratchpad/tools/code_versions.py --restore <date> --to <folder> does the same.
set -euo pipefail

SNAP="${1:?give the snapshot .tar.gz}"
shift
[ -f "$SNAP" ] || { echo "no such file: $SNAP"; exit 1; }
NAME="$(basename "$SNAP" .tar.gz)"
SIDE="$HOME/restore-${NAME#code-snapshot-}"

if [ ! -d "$SIDE" ]; then
  mkdir -p "$SIDE"
  tar -xzf "$SNAP" -C "$SIDE"
  echo "unpacked into $SIDE"
fi

if [ "${1:-}" != "--put" ]; then
  echo "files that differ from the home folder now (snapshot vs now):"
  n=0
  while IFS= read -r f; do
    f="${f#./}"
    if [ ! -e "$HOME/$f" ]; then echo "  missing now: $f"; n=$((n+1))
    elif ! cmp -s "$SIDE/$f" "$HOME/$f"; then echo "  changed:     $f"; n=$((n+1)); fi
  done < "$SIDE/files.txt"
  echo "$n file(s). Put one back with: bash $0 $SNAP --put <path> [...]"
  echo "System files (crontab.txt, system/) are in $SIDE for copying by hand."
  exit 0
fi

shift
T="$(date +%Y%m%d-%H%M%S)"
for f in "$@"; do
  f="${f#./}"
  [ -f "$SIDE/$f" ] || { echo "SKIP not in snapshot: $f"; continue; }
  if [ -e "$HOME/$f" ]; then cp -p "$HOME/$f" "$HOME/$f.before-restore-$T"; fi
  mkdir -p "$(dirname "$HOME/$f")"
  cp -p "$SIDE/$f" "$HOME/$f"
  echo "restored $f (old copy: $f.before-restore-$T)"
done
