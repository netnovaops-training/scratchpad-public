#!/bin/sh
# Read-only: list every file in jay's "New Music Backup" with size + md5 (ticket P2-BAK-music-clean-up-nas-never-happened).
D="/volume1/homes/jay/New Music Backup"
cd "$D" || exit 1
find . -type f | while IFS= read -r f; do
  s=$(stat -c %s "$f"); m=$(md5sum "$f" | cut -c1-32)
  printf '%s\t%s\t%s\n' "$m" "$s" "$f"
done
