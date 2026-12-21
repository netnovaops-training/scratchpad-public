"""Plan the 9 exact-duplicate moves in jay's 'New Music Backup' (keep shortest name per md5; move the rest
to #recycle/nmb-dupes-2026-12-09 keeping their path). Prints a NAS shell script; writes ~/music-sort/nmb-dupes-undo.tsv.
Ticket P2-BAK-music-clean-up-nas-never-happened, 2026-12-09."""
import os, shlex, collections
H = os.path.expanduser("~/music-sort")
SRC = "/volume1/homes/jay/New Music Backup"
HOLD = "/volume1/homes/jay/#recycle/nmb-dupes-2026-12-09"
g = collections.defaultdict(list)
for line in open(os.path.join(H, "nmb-inventory.tsv"), encoding="utf-8"):
    m, s, p = line.rstrip("\n").split("\t")
    g[m].append(p[2:])
out, undo = ["set -e"], []
for m, ps in sorted(g.items()):
    if len(ps) < 2: continue
    ps.sort(key=lambda p: (len(p), p))
    for p in ps[1:]:
        a, b = f"{SRC}/{p}", f"{HOLD}/{p}"
        out.append(f"mkdir -p {shlex.quote(os.path.dirname(b))}")
        out.append(f"[ -f {shlex.quote(a)} ] && [ ! -e {shlex.quote(b)} ] && mv -n {shlex.quote(a)} {shlex.quote(b)}")
        undo.append(f"{b}\t{a}\t{m}\tkept={ps[0]}")
open(os.path.join(H, "nmb-dupes-undo.tsv"), "w").write("\n".join(undo) + "\n")
print("\n".join(out)); print("echo moved", len(undo))
