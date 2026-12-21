"""music_beet_modify.py (2026-12-19): apply tag changes through `beet modify` (Library is beets-owned).

Runs inside music-sort:2026-12-19 (entrypoint python3), reading a TSV of: id <TAB> field <TAB> [old <TAB>] value
(several lines per id allowed). Songs that get the same set of changes are changed in one call.
beet modify writes the tags into the files (write: yes) and moves the file to its new path
(paths use $cartist/$ctitle). No file is ever deleted. Log: printed lines, one per call.
  docker run --rm --entrypoint python3 -v nas_music_relay:/music -v ~/music-sort:/config \
    -v ~/music-fix-1219:/work music-sort:2026-12-19 /work/music_beet_modify.py /work/<plan>.tsv
"""
import collections
import subprocess
import sys

changes = collections.defaultdict(dict)
for ln in open(sys.argv[1], encoding="utf-8"):
    parts = ln.rstrip("\n").split("\t")
    # value = LAST column: plans are either "id field value" or "id field old new" (12-19 bug: read old -> no-op)
    if len(parts) >= 3 and parts[0].isdigit() and parts[-1] != "":
        changes[int(parts[0])][parts[1]] = parts[-1]
groups = collections.defaultdict(list)
for i, ch in changes.items():
    groups[tuple(sorted(ch.items()))].append(i)
done = fail = 0
for ch, ids in groups.items():
    for k in range(0, len(ids), 50):
        part = ids[k:k + 50]
        q = []
        for j, i in enumerate(part):
            q += ([","] if j else []) + [f"id:{i}"]
        r = subprocess.run(["beet", "modify", "-y"] + q + [f"{f}={v}" for f, v in ch], capture_output=True, text=True)
        if r.returncode == 0:
            done += len(part)
        else:
            fail += len(part)
            print("FAILED", part[:3], r.stderr.strip()[-200:], flush=True)
    if (done + fail) % 100 < len(ids):
        print(f"progress done {done} failed {fail}", flush=True)
print(f"FINISHED done {done} failed {fail}", flush=True)
