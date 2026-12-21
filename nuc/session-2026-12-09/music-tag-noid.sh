#!/bin/bash
# Music sort step 4 (2026-12-09, Jason: "tag the new ones and compare"). Waits for the first dedupe
# (DEDUPE-DONE in dedupe.out), then:
#  1. looks up the no-id files (no-id.list) on MusicBrainz (normal import, singletons; unsure -> skipped)
#  2. matched ones are now in the library with ids: their copies in /music/Library-needs-a-look are moved to
#     /music/to-delete-2027-01-08/needs-a-look-matched (30 d hold); unmatched stay in needs-a-look
#  3. runs the dedupe again (same rules) so the newly tagged songs are compared with the library
# COPY only for originals, as before.
set -u
cd /home/user/music-sort
IMG=music-sort:2026-12-08
until grep -q -E "DEDUPE-DONE|NOT run" dedupe.out 2>/dev/null; do sleep 120; done
grep -q "NOT run" dedupe.out && { echo "$(date) first dedupe did not run; step 4 NOT run"; exit 1; }
[ -s no-id.list ] || { echo "$(date) no-id.list empty; nothing to tag"; exit 0; }
echo "$(date) TAG start: $(wc -l < no-id.list) files"
: > pass4.log
xargs -d '\n' -a no-id.list -n 50 docker run --rm --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/config $IMG \
  import -s --noincremental -l /config/pass4.log > pass4.out 2>&1
echo "$(date) TAG rc=$?"
grep -q Traceback pass4.out && { echo "$(date) STOPPED: tag crashed (see pass4.out)"; exit 1; }
docker run --rm -i --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/w --entrypoint python $IMG - <<'PY'
import os, shutil
skipped = set()
for l in open("/w/pass4.log", encoding="utf-8", errors="replace"):
    if l.startswith("skip "):
        skipped.update(p for p in l[5:].rstrip("\n").split("; ") if p)
moved = 0
for l in open("/w/no-id.list", encoding="utf-8"):
    f = l.rstrip("\n")
    if not f or f in skipped:
        continue
    rel = os.path.relpath(f, "/music")
    src = os.path.join("/music/Library-needs-a-look", rel)
    if os.path.exists(src):
        dst = os.path.join("/music/to-delete-2027-01-08/needs-a-look-matched", rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.move(src, dst); moved += 1
print("matched and moved out of needs-a-look:", moved, "| still unmatched:", len(skipped))
PY
echo RESUME-DONE > resume-noid.out
sed 's/resume\.out/resume-noid.out/g; s/DEDUPE-DONE/DEDUPE2-DONE/' dedupe_apply.sh > dedupe2.sh
bash dedupe2.sh > dedupe2.out 2>&1
echo "$(date) STEP4 done: $(tail -3 dedupe2.out | tr '\n' ' ')"
echo "Music step 4 done (no-id songs tagged + second dedupe), see ~/music-sort/tag-noid.out" >> /home/user/music-sort.alert
