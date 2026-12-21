#!/bin/bash
# Apply the music dedupe (2026-12-09, Jason's rules in music_dedupe.py). Waits for the resumed sort to print
# RESUME-DONE (gives up if it prints STOPPED), plans on the live DB, moves each extra copy from
# /music/Library/<p> to /music/to-delete-2027-01-08/duplicates/<p> (held 30 days), then drops those rows
# from beets with `beet remove -f` (no -d, so beets deletes no files). Originals are never touched.
set -u
cd /home/user/music-sort
IMG=music-sort:2026-12-08
until grep -q -E "RESUME-DONE|STOPPED" resume.out; do sleep 120; done
grep -q STOPPED resume.out && { echo "$(date) sort stopped; dedupe NOT run"; exit 1; }
python3 -I music_dedupe.py plan /home/user/music-sort/library.db || exit 1
echo "$(date) moving $(wc -l < dedupe-plan.tsv) files"
docker run --rm -i --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/w --entrypoint python $IMG - <<'PY'
import os, shutil
moved = missing = 0
for line in open("/w/dedupe-plan.tsv", encoding="utf-8", errors="surrogateescape"):
    _d, _k, p = line.rstrip("\n").split("\t", 2)
    src = p if p.startswith("/") else os.path.join("/music/Library", p)
    rel = os.path.relpath(src, "/music/Library")
    dst = os.path.join("/music/to-delete-2027-01-08/duplicates", rel)
    if not os.path.exists(src):
        missing += 1; continue
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.move(src, dst); moved += 1
print("moved", moved, "missing", missing)
PY
# Drop the moved songs from the beets database (beets API; remove(delete=False) touches no files; an album
# left with no songs is dropped too). Tested on a DB snapshot 12-09: item 2137 removed, file untouched.
docker run --rm -i --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/w --entrypoint python $IMG - <<'PY'
from beets.library import Library
lib = Library("/w/library.db", "/music/Library")
n = 0
with lib.transaction():
    for line in open("/w/dedupe-plan.tsv", encoding="utf-8", errors="surrogateescape"):
        item = lib.get_item(int(line.split("	", 1)[0]))
        if item is not None:
            item.remove(delete=False, with_album=True); n += 1
print("db rows removed", n)
PY
docker run --rm --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/config $IMG stats 2>&1 | grep -E "Tracks|Albums"
echo "Music dedupe done: $(wc -l < dedupe-plan.tsv) extra copies moved to to-delete-2027-01-08/duplicates" >> /home/user/music-sort.alert
echo "DEDUPE-DONE"
