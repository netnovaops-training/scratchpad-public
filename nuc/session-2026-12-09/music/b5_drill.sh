#!/bin/bash
# b5_drill.sh - music ticket part B5 restore drill (2026-12-09, AFK run).
# Proves the 30-day hold can be restored: 10 random held extras (to-delete-2027-01-08/duplicates) are copied
# to a temp folder on the NUC, checksum-compared with the held file, and decoded end to end with ffmpeg.
# Then library.db.before-dedupe-20261209 is copied to a temp path and opened (integrity_check + row counts).
# The NAS is mounted READ-ONLY here; nothing on the NAS is written. Temp folder: /tmp/afkm-drill (literal).
set -u
IMG=music-sort:2026-12-08
mkdir -p /tmp/afkm-drill
docker run --rm --user 0 --entrypoint sh -v nas_music_relay:/music:ro -v /tmp/afkm-drill:/out "$IMG" -c '
  set -u
  find /music/to-delete-2027-01-08/duplicates -type f \( -name "*.mp3" -o -name "*.flac" -o -name "*.m4a" \) \
    | shuf -n 10 > /out/pick.txt
  ok=0; bad=0; i=0
  while IFS= read -r f; do
    i=$((i+1)); ext="${f##*.}"; cp "$f" "/out/$i.$ext"
    a=$(sha256sum "$f" | cut -c1-64); b=$(sha256sum "/out/$i.$ext" | cut -c1-64)
    if [ "$a" = "$b" ] && ffmpeg -v error -nostdin -i "/out/$i.$ext" -f null - 2>/out/$i.err && [ ! -s /out/$i.err ]; then
      ok=$((ok+1)); echo "OK   $f"
    else
      bad=$((bad+1)); echo "BAD  $f (sha_match=$([ "$a" = "$b" ] && echo y || echo n)) $(head -c 200 /out/$i.err)"
    fi
  done < /out/pick.txt
  echo "files ok=$ok bad=$bad of $i"
'
cp /home/user/music-sort/library.db.before-dedupe-20261209 /tmp/afkm-drill/before.db
python3 - <<'EOF'
import sqlite3
c = sqlite3.connect("file:/tmp/afkm-drill/before.db?mode=ro", uri=True)
print("db integrity:", c.execute("pragma integrity_check").fetchone()[0])
print("db items:", c.execute("select count(*) from items").fetchone()[0],
      "albums:", c.execute("select count(*) from albums").fetchone()[0])
EOF
