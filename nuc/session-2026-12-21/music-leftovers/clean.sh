#!/bin/sh
# clean.sh (2026-12-22, Jason: yes): delete the 68 leftover files listed in /list.tsv (made by find just before),
# path by path, inside "Jason's Music" only; then remove folders left empty (never the share root). No rm -r.
set -eu
R="/music/Jason's Music"
n=0
while IFS="$(printf '\t')" read -r size rel; do
  case "$rel" in ./*) ;; *) echo "skip odd path: $rel"; continue;; esac
  case "$rel" in *..*) echo "skip ..: $rel"; continue;; esac
  rm -f -- "$R/${rel#./}" && n=$((n + 1))
done < /list.tsv
echo "files deleted: $n"
find "$R" -mindepth 1 -depth -type d -empty -print -delete | sed 's/^/empty folder removed: /'
echo "left:"; find "$R" -mindepth 1 | head -20
