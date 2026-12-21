#!/usr/bin/env bash
# Restore drill for the encrypted project-base copy on Google Drive. NUC: ~/nuc-homelab/bin/restore_drill_project_base.sh
# Ticket P1-BAK-export-whole-project-base-media-private, Verification Gate ("restore to a temp folder, compare").
#
# Read-only towards Drive: it only runs `rclone copy` FROM gdcrypt:current into a new temp folder, then compares
# that folder with the staging copy (~/export-staging/project-base) byte for byte (sha256 lists + diff).
# Same crypt settings as ~/bin/export-to-drive.sh; the passphrase comes from Proton Pass into an env var for this
# run only and is never printed or written to disk.
# Usage: restore_drill_project_base.sh [SUBDIR ...]   default: nuc/career-plan pi LEFT-OUT.md (small, fast)
#        restore_drill_project_base.sh SAMPLE [N]    N random files from the whole tree (default 200)
#        restore_drill_project_base.sh ALL           whole tree (2.4 GB, 53k files: hours at ~80 files/min)
# Exit: 0 = restored copy matches staging; 1 = mismatch or setup error.
#
# OUTCOME 2026-12-19 (autopilot): verified. Default subset MATCH (career-plan 8, pi 19, LEFT-OUT.md 1) and
# SAMPLE 200 MATCH (gitea 99, nuc 20, pc/Projects 39, pc/scratchpad 16, pc/www 26), rc 0. A restore of nuc+gitea
# (31k files) was stopped after 11 min at 874 files: Drive gives ~80 files/min, hence the SAMPLE mode.
set -euo pipefail
SRC="$HOME/export-staging/project-base"
[ -d "$SRC" ] || { echo "no $SRC"; exit 1; }
if [ "$#" -eq 0 ]; then set -- nuc/career-plan pi LEFT-OUT.md; fi
PW="$(~/bin/pass item view --vault-name "NUC services" --item-title "rclone crypt project-base (Google Drive export)" --field password | tr -d '\r\n')"
[ "${#PW}" -ge 32 ] || { echo "passphrase not readable (length ${#PW})"; exit 1; }
export RCLONE_CONFIG_GDCRYPT_TYPE=crypt
export RCLONE_CONFIG_GDCRYPT_REMOTE="gdrive:Backups/project-base-encrypted"
export RCLONE_CONFIG_GDCRYPT_FILENAME_ENCRYPTION=standard
export RCLONE_CONFIG_GDCRYPT_DIRECTORY_NAME_ENCRYPTION=true
RCLONE_CONFIG_GDCRYPT_PASSWORD="$(printf %s "$PW" | ~/bin/rclone obscure -)"
export RCLONE_CONFIG_GDCRYPT_PASSWORD
unset PW
OUT="$(mktemp -d "$HOME/tmp-restore-drill.XXXXXX")"
echo "restore into $OUT"
fail=0
if [ "$1" = "SAMPLE" ]; then
  # Random sample across the whole tree: full restore runs at ~80 files/min from Drive (12-19 test: 874 files in
  # 11 min), so 31k+ files would take hours. A spread sample proves the crypt key, names and contents restore.
  n="${2:-200}"
  (cd "$SRC" && find . -type f -printf '%P\n' | shuf -n "$n" | sort) > "$OUT.list"
  ~/bin/rclone copy gdcrypt:current "$OUT" --files-from "$OUT.list" --log-level ERROR --transfers 8
  a="$(cd "$SRC" && tr '\n' '\0' < "$OUT.list" | xargs -0 -r sha256sum)"
  b="$(cd "$OUT" && tr '\n' '\0' < "$OUT.list" | xargs -0 -r sha256sum 2>&1)"
  nb="$(find "$OUT" -type f | wc -l)"
  if [ "$a" = "$b" ]; then echo "MATCH SAMPLE: $n random files, $nb restored, sha256 equal"
  else echo "DIFF SAMPLE: $n random files, $nb restored"; diff <(echo "$a") <(echo "$b") | head -10; fail=1; fi
  echo "sample list: $OUT.list; drill folder: $OUT (move both to trash with rm when done)"
  exit "$fail"
fi
for p in "$@"; do
  if [ "$p" = "ALL" ]; then p=""; fi
  if [ -f "$SRC/$p" ]; then
    ~/bin/rclone copyto "gdcrypt:current/$p" "$OUT/$p" --log-level ERROR
  else
    ~/bin/rclone copy "gdcrypt:current/$p" "$OUT/$p" --log-level ERROR --transfers 8
  fi
  a="$(cd "$SRC" && find "./$p" -type f -print0 | sort -z | xargs -0 -r sha256sum)"
  b="$(cd "$OUT" && find "./$p" -type f -print0 | sort -z | xargs -0 -r sha256sum)"
  na="$(printf '%s' "$a" | grep -c . || true)"; nb="$(printf '%s' "$b" | grep -c . || true)"
  if [ "$a" = "$b" ]; then echo "MATCH ${p:-ALL}: $na files in staging, $nb restored"
  else echo "DIFF ${p:-ALL}: $na files in staging, $nb restored"; diff <(echo "$a") <(echo "$b") | head -10; fail=1; fi
done
echo "drill folder left for checking: $OUT (move to trash with rm when done)"
exit "$fail"
