#!/bin/sh
# music_tidy.sh (2026-12-19): nightly guard so the music collection STAYS fixed (Jason: "make that permanent").
# Same safe steps as the 12-19 repair, each a no-op when nothing is wrong:
#   1. duplicates  -> beet move to Music/#recycle/music-dupes-<date> + beet remove (Jason 12-19: dupes go to the
#      recycle bin; the NAS empties it Mon+Thu, so they are gone for good after that; the best copy stays)
#   2. songs under 30 seconds -> #recycle/music-short-<date>, same way (Jason 12-19: "remove any songs under 30 seconds")
#   3. one spelling per artist/album + stand-in characters fixed (beet modify, written into the files)
#   4. Navidrome: rescan, re-point playlist entries whose song moved, clear dead entries
# Skips the night when another beets job is running. Lock: one run at a time. Log: ~/logs/music-tidy.log
# Cron (NUC): 40 4 * * *  /home/user/music-sort/tidy/music_tidy.sh >> /home/user/logs/music-tidy.log 2>&1
set -u
T=/home/user/music-sort/tidy
W=$T/work
D=$(date +%F)
IMG=music-sort:2026-12-19
B="docker run --rm -v nas_music_relay:/music -v /home/user/music-sort:/config $IMG"
ND="http://100.64.0.11:4533"
H="X-Auth-Email: user1@example.com"
say() { echo "$(date '+%F %T') $*"; }
mkdir -p "$W"
exec 9>"$T/.lock"
flock -n 9 || { say "another tidy run is busy"; exit 0; }
if docker ps --format '{{.Image}} {{.Names}}' | grep -q "music-sort"; then say "a beets job is running; skip tonight"; exit 0; fi

# move ids (file $1) to /music/$2 through beets, 50 at a time
park() {
  docker run --rm -v nas_music_relay:/music alpine sh -c "mkdir -p '/music/$2'"
  split -l 50 "$1" "$W/batch."
  for f in "$W"/batch.*; do
    q=$(sed 's/^/id:/' "$f" | paste -sd, - | sed 's/,/ , /g')
    # shellcheck disable=SC2086
    $B move -d "/music/$2" $q >/dev/null 2>>"$W/err" && $B remove -f $q >/dev/null 2>>"$W/err" ||
      say "FAILED batch $(head -1 "$f")"
    rm -f "$f"
  done
}

cp /home/user/music-sort/library.db "$W/beets-library.db"
python3 -I "$T/music_dupes_plan.py" "$W/beets-library.db" "$W/dupes.tsv" | head -1 | sed "s/^/$(date '+%F %T') dupes: /"
# same-file rows (path differs only in case = one file on the NAS): drop the extra beets row only, never move
awk -F'\t' '$3=="same-file"{print $2}' "$W/dupes.tsv" | sort -un > "$W/row-ids"
if [ -s "$W/row-ids" ]; then
  q=$(sed 's/^/id:/' "$W/row-ids" | paste -sd, - | sed 's/,/ , /g')
  # shellcheck disable=SC2086
  $B remove -f $q >/dev/null 2>>"$W/err" && say "same-file extra rows dropped: $(wc -l < "$W/row-ids")"
fi
awk -F'\t' '$3!="same-file"{print $2}' "$W/dupes.tsv" | sort -un > "$W/drop-ids"
# safety: a normal night finds a handful; hundreds means something upstream changed -> stop and say so
if [ "$(wc -l < "$W/drop-ids")" -gt 300 ]; then say "STOP: $(wc -l < "$W/drop-ids") duplicates planned (cap 300); check $W/dupes.tsv by hand"; : > "$W/drop-ids"; fi
if [ -s "$W/drop-ids" ]; then
  cp /home/user/music-sort/library.db "/home/user/music-sort/library.db.before-tidy-$D"
  park "$W/drop-ids" "#recycle/music-dupes-$D"; say "dupes parked: $(wc -l < "$W/drop-ids")"
fi

cp /home/user/music-sort/library.db "$W/beets-library.db"
python3 -c "
import sqlite3
db=sqlite3.connect('file:$W/beets-library.db?mode=ro&immutable=1',uri=True)
print('\n'.join(str(r[0]) for r in db.execute(\"select id from items where length<30\")))" | sed '/^$/d' > "$W/broken-ids"
if [ -s "$W/broken-ids" ]; then park "$W/broken-ids" "#recycle/music-short-$D"; say "songs under 30 s to recycle: $(wc -l < "$W/broken-ids")"; fi

cp /home/user/music-sort/library.db "$W/beets-library.db"
python3 -I "$T/music_names_plan.py" "$W/beets-library.db" "$W/names.tsv" | head -1 | sed "s/^/$(date '+%F %T') names: /"
if [ "$(wc -l < "$W/names.tsv")" -gt 500 ]; then say "STOP: $(wc -l < "$W/names.tsv") name changes planned (cap 500); check $W/names.tsv by hand"
elif [ -s "$W/names.tsv" ]; then
  docker run --rm --entrypoint python3 -v nas_music_relay:/music -v /home/user/music-sort:/config -v "$T":/work $IMG \
    /work/music_beet_modify.py /work/work/names.tsv | tail -1 | sed "s/^/$(date '+%F %T') names applied: /"
fi

# Navidrome: rescan, then re-point playlists, then clear what is still missing
curl -s -H "$H" "$ND/rest/startScan.view?v=1.16.1&c=tidy&f=json" > /dev/null
for _ in $(seq 1 120); do
  sleep 15
  s=$(curl -s -H "$H" "$ND/rest/getScanStatus.view?v=1.16.1&c=tidy&f=json" | python3 -c "import json,sys;print(json.load(sys.stdin)['subsonic-response']['scanStatus']['scanning'])" 2>/dev/null)
  [ "$s" = "False" ] && break
done
miss=$(curl -s -D - -o /dev/null -H "$H" "$ND/api/missing?_start=0&_end=1" | tr -d '\r' | awk -F': ' 'tolower($1)=="x-total-count"{print $2}')
say "navidrome missing after scan: ${miss:-?}"
if [ "${miss:-0}" != "0" ]; then
  ssh -o BatchMode=yes -p 850 jason@100.64.0.11 'docker run --rm -v alex_navidrome_data:/data:ro -v /tmp:/out python:3.13-slim python3 -c "
import sqlite3; s=sqlite3.connect(\"file:/data/navidrome.db?mode=ro\",uri=True); d=sqlite3.connect(\"/out/nd-tidy.db\"); s.backup(d); d.close()" >/dev/null 2>&1'
  ssh -o BatchMode=yes -p 850 jason@100.64.0.11 'cat /tmp/nd-tidy.db' > "$W/navidrome.db"
  ssh -o BatchMode=yes -p 850 jason@100.64.0.11 'docker run --rm -v /tmp:/out alpine rm -f /out/nd-tidy.db'
  python3 -I "$T/music_playlists_fix.py" "$W" --apply --relink-only | grep -c "relinked': [1-9]" | sed "s/^/$(date '+%F %T') playlists re-pointed: /"
  curl -s -m 600 -X DELETE -H "$H" "$ND/api/missing" -o /dev/null -w "$(date '+%F %T') navidrome dead entries cleared: %{http_code}\n"
fi
# Navidrome ignores #recycle only with an .ndignore inside (ND_IGNOREDPATTERNS cannot match a leading #)
docker run --rm -v nas_music_relay:/music alpine sh -c "[ -d '/music/#recycle' ] && touch '/music/#recycle/.ndignore'" 2>/dev/null
say "tidy done"
