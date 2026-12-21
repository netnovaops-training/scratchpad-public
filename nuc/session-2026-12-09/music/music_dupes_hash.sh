#!/bin/sh
# music_dupes_hash.sh - NAS, 12-11: md5 every same-size candidate from Navidrome (dupe_cand.tsv: size<TAB>path
# under /volume1/Music). Read-only. Output: music.md5 (md5<TAB>size<TAB>path), DONE when finished.
# Start: setsid nohup sh music_dupes_hash.sh >/dev/null 2>&1 </dev/null &
W=/volume1/homes/jay/_music-dupes-2026-12-11
cd "$W" || exit 1
: > music.md5
while IFS="$(printf '\t')" read -r size path; do
  f="/volume1/Music/$path"
  [ -f "$f" ] || { printf 'MISSING\t%s\t%s\n' "$size" "$path" >> music.md5; continue; }
  m=$(md5sum "$f" | cut -c1-32)
  printf '%s\t%s\t%s\n' "$m" "$size" "$path" >> music.md5
done < dupe_cand.tsv
date > DONE
