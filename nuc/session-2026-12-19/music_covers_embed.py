"""music_covers_embed.py (2026-12-19): embed the covers found by music_covers_find.py, through beets.

Runs inside music-sort:2026-12-19 (entrypoint python3):
  docker run --rm --entrypoint python3 -v nas_music_relay:/music -v ~/music-sort:/config \
    -v ~/music-fix-1219:/work music-sort:2026-12-19 /work/music_covers_embed.py /work/covers.tsv
Input covers.tsv: id <TAB> image path <TAB> source. Songs sharing one image get one `beet embedart -y -f` call
(batches of 50 ids). embedart only adds the picture to the tags; it never moves or deletes a file.
"""
import collections
import subprocess
import sys

by_img = collections.defaultdict(list)
for ln in open(sys.argv[1], encoding="utf-8"):
    parts = ln.rstrip("\n").split("\t")
    if len(parts) >= 2 and parts[0].isdigit() and parts[1]:
        by_img[parts[1]].append(int(parts[0]))
done = fail = 0
for img, ids in by_img.items():
    for k in range(0, len(ids), 50):
        part = ids[k:k + 50]
        q = []
        for j, i in enumerate(part):
            q += ([","] if j else []) + [f"id:{i}"]
        r = subprocess.run(["beet", "embedart", "-y", "-f", img] + q, capture_output=True, text=True)
        if r.returncode == 0:
            done += len(part)
        else:
            fail += len(part)
            print("FAILED", part[:3], r.stderr.strip()[-200:], flush=True)
print(f"FINISHED images {len(by_img)} songs done {done} failed {fail}", flush=True)
