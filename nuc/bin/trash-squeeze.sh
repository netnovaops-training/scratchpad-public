#!/usr/bin/env bash
# trash-squeeze.sh - compress what the safe rm (trash-put, 30-day trash) keeps, so it takes less space (T0938).
#
# Jason, 2026-11-20: "change the saved rm scripts to be able to be compressed too to save space".
# Each top-level trash item older than 1 day and bigger than 1 MB is compressed with zstd:
#   folder  -> <name>.tar.zst      file -> <name>.zst      (already-compressed types are left alone)
# Its .trashinfo is renamed to match and its Path= line gets the same suffix, so `trash-list` and
# `trash-restore` still find it; after a restore, `trash-unsqueeze <restored path>` unpacks it in place.
# The 30-day `trash-empty 30` (cron 03:07) still removes it on time: the deletion date is kept.
# Nothing is ever deleted unless the compressed copy was written and tested (zstd -t) first.
#
#   trash-squeeze.sh [--dry-run]        cron 03:00 on the NUC and the Pi
# Log: ~/trash-squeeze.log (one line per item + a summary with space before/after).
set -uo pipefail
T="${XDG_DATA_HOME:-$HOME/.local/share}/Trash"
LOG="$HOME/trash-squeeze.log"
DRY=0; [ "${1:-}" = "--dry-run" ] && DRY=1
SKIP_EXT='\.(zst|gz|tgz|xz|bz2|zip|7z|rar|jpg|jpeg|png|webp|gif|heic|mp4|mkv|mov|avi|mp3|m4a|ogg|flac|pdf|epub|cbz)$'
before=$(du -sk "$T/files" 2>/dev/null | cut -f1)
done_n=0
cd "$T/files" 2>/dev/null || exit 0
# T0951 (2026-11-21): the deletes below are relative names, so make sure they can only ever happen inside
# the trash's files folder (memory rule: never a state-dependent rm).
# T0963 (2026-11-21): the old check compared this folder with itself (always true). Now the real folder must
# end in /Trash/files, so a wrong XDG_DATA_HOME or a symlinked T can never point the deletes somewhere else.
case "$(pwd -P)" in */Trash/files) ;; *) echo "[$(date '+%F %T')] not in a Trash/files folder, stopped" >> "$LOG"; exit 1 ;; esac
for item in * .[!.]*; do
  [ -e "$item" ] || continue
  info="$T/info/$item.trashinfo"
  [ -f "$info" ] || continue
  [[ "${item,,}" =~ $SKIP_EXT ]] && continue   # T0963: lower-cased, so .JPG / .MP4 are skipped too
  # older than 1 day by the deletion date recorded in .trashinfo
  ddate=$(sed -n 's/^DeletionDate=//p' "$info")
  [ -n "$ddate" ] || continue
  [ "$(date -d "$ddate" +%s 2>/dev/null || echo 0)" -lt "$(date -d '-1 day' +%s)" ] || continue
  size=$(du -sk -- "$item" | cut -f1)
  [ "$size" -gt 1024 ] || continue
  if [ -d "$item" ]; then out="$item.tar.zst"; else out="$item.zst"; fi
  [ -e "$out" ] && continue
  if [ "$DRY" = 1 ]; then echo "would squeeze $item (${size} KB) -> $out"; continue; fi
  if [ -d "$item" ]; then
    tar -cf - -- "$item" 2>/dev/null | zstd -q -T0 -10 -o "$out" || { rm -f -- "$out"; continue; }
  else
    zstd -q -T0 -10 -o "$out" -- "$item" || { rm -f -- "$out"; continue; }
  fi
  zstd -q -t -- "$out" || { rm -f -- "$out"; echo "[$(date '+%F %T')] TEST FAILED, kept $item" >> "$LOG"; continue; }
  suffix="${out#"$item"}"
  # T0951 (2026-11-21): the new .trashinfo is written to a temp name, checked (it must still hold the
  # DeletionDate and a Path= ending in the suffix) and renamed into place BEFORE anything old is removed.
  # BEFORE: `sed ... > new && rm old-info` then `rm -rf item` ran even when sed failed, leaving a .zst with
  # no .trashinfo that trash-restore could not find. Now any failure removes only the .zst this run made
  # and keeps the original item and its .trashinfo untouched.
  newinfo="$T/info/$out.trashinfo"
  tmpinfo="$newinfo.tmp.$$"
  if sed "s|^Path=\\(.*\\)$|Path=\\1$suffix|" "$info" > "$tmpinfo" \
     && grep -q "^DeletionDate=" "$tmpinfo" && grep -q "^Path=.*$(printf '%s' "$suffix" | sed 's/\./\\./g')\$" "$tmpinfo" \
     && mv -f -- "$tmpinfo" "$newinfo"; then
    rm -f -- "$info"
    rm -rf -- "$item"
  else
    rm -f -- "$tmpinfo" "$out"
    echo "[$(date '+%F %T')] INFO REWRITE FAILED, kept $item" >> "$LOG"
    continue
  fi
  after_k=$(du -sk -- "$out" | cut -f1)
  echo "[$(date '+%F %T')] squeezed $item ${size}K -> ${after_k}K" >> "$LOG"
  done_n=$((done_n + 1))
done
after=$(du -sk "$T/files" 2>/dev/null | cut -f1)
[ "$DRY" = 1 ] || echo "[$(date '+%F %T')] trash-squeeze: $done_n items, trash ${before}K -> ${after}K" >> "$LOG"
