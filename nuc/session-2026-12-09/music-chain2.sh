#!/bin/bash
# chain2.sh (2026-12-09, music ticket parts B2-B4; Jason: dedupe done, now "the rest of that ticket", one-case folders).
# 1 orphans: the 951 Library files no DB row points to (Drive _Conflict renames) are imported as-is and MOVED
#   into place (they are already inside Library; copying would double them).
# 2 crashed batches: the whole with-id list again with duplicate_action skip; songs already in the library
#   are skipped, so only the ~600 from the 3 crashed batches go in. Crashes are counted, not fatal.
# 3 no-ID songs (586): online MusicBrainz match as singletons, copy; unsure ones skipped and listed.
# 4 one-case names: canon.json rebuilt, beet move, empty folders removed (find -delete, no rm).
# 5 dedupe again (same rules) with dedupe_now.sh.
set -u
cd /home/user/music-sort
IMG=music-sort:2026-12-08
R="docker run --rm --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/config $IMG"
PY="docker run --rm -i --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/config --entrypoint python $IMG"
log(){ echo "$(date "+%F %T") $*"; }
printf "import:\n  copy: no\n  move: yes\n  duplicate_action: keep\n" > config-move.yaml
log "1 orphans: $(wc -l < orphans.list)"
xargs -d "\n" -a orphans.list -n 50 $R -c /config/config-move.yaml import -A -s --noincremental -l /config/orphans.log > orphans.out 2>&1
log "1 done rc=$? tracebacks=$(grep -c Traceback orphans.out)"
log "2 with-id re-import (skip dups): $(wc -l < with-id.list)"
xargs -d "\n" -a with-id.list -n 50 $R -c /config/config-resume.yaml import -A -s --noincremental -l /config/pass2b.log > pass2b.out 2>&1
log "2 done rc=$? tracebacks=$(grep -c Traceback pass2b.out)"
grep -B3 Traceback pass2b.out | grep "^/music" > crash-files.txt; log "2 crash-near files: $(wc -l < crash-files.txt)"
log "3 no-id online: $(wc -l < no-id.list)"
xargs -d "\n" -a no-id.list -n 50 $R import -s --noincremental -l /config/pass4.log > pass4.out 2>&1
log "3 done rc=$? tracebacks=$(grep -c Traceback pass4.out)"
grep "^skip " pass4.log | cut -c6- | tr ";" "\n" | sed "s/^ //" | grep . > no-id-unmatched.txt; log "3 unmatched: $(wc -l < no-id-unmatched.txt)"
$PY /config/reconcile.py canon
$R move > move.out 2>&1; log "4 move rc=$? $(head -1 move.out)"
docker run --rm --user 0 -v nas_music_relay:/music alpine find /music/Library -mindepth 1 -type d -empty -delete
$PY /config/reconcile.py relink; $PY /config/reconcile.py orphans
log "4 conflicts left: $(docker run --rm -v nas_music_relay:/music:ro alpine sh -c "find /music/Library -name \"*_Conflict*\" | wc -l")"
./dedupe_now.sh > dedupe2.out 2>&1; log "5 dedupe2: $(grep -E "moved|Tracks" dedupe2.out | tr "\n" " ")"
log "CHAIN2-DONE"
