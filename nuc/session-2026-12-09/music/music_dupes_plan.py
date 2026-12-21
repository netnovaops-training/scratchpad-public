#!/usr/bin/env python3
"""music_dupes_plan.py - plan exact-duplicate moves in the NAS Music share (12-11, Jason: "Can we remove the duplicates").
Input: music.md5 from music_dupes_hash.sh (md5<TAB>size<TAB>path under /volume1/Music; only same-size candidates
taken from Navidrome were hashed). Same md5 = same bytes. One copy per md5 is kept, chosen by folder order below
(the main libraries first, backups last), then shortest path. The rest move to Music/#recycle/dupes-2026-12-11/<path>
(Navidrome ignores #recycle; DSM empties it on its own schedule). Nothing is deleted.
Usage on the NUC: python3 music_dupes_plan.py music.md5 > move.sh   (writes music-dupes-undo.tsv + prints counts to stderr)
Undo: each undo line is held<TAB>original<TAB>md5<TAB>kept; mv -n held original."""
import collections, os, shlex, sys

ROOT, HOLD = "/volume1/Music", "/volume1/Music/#recycle/dupes-2026-12-11"
ORDER = ["Jason's Music", "YouTube Music", "Library", "Mom's Music", "mom", "Jasons Personal Selection",
         "Jasons Personal Selection_1", "music backup", "SynologyDrive"]


def rank(p):
    top = p.split("/", 1)[0]
    return (ORDER.index(top) if top in ORDER else 5, len(p), p)


groups = collections.defaultdict(list)
for line in open(sys.argv[1], encoding="utf-8", errors="surrogateescape"):
    m, size, p = line.rstrip("\n").split("\t", 2)
    if m != "MISSING":
        groups[m].append((int(size), p))
out, undo = ["set -u", "n=0"], []
by_top, freed = collections.Counter(), 0
for m, items in sorted(groups.items()):
    if len(items) < 2:
        continue
    items.sort(key=lambda t: rank(t[1]))
    keep = items[0][1]
    for size, p in items[1:]:
        if p.startswith("Jason's Music/"):   # beets owns this folder; its own duplicates are beets' job
            continue
        a, b = f"{ROOT}/{p}", f"{HOLD}/{p}"
        out.append(f"mkdir -p {shlex.quote(os.path.dirname(b))}")
        out.append(f"[ -f {shlex.quote(a)} ] && [ ! -e {shlex.quote(b)} ] && mv -n {shlex.quote(a)} {shlex.quote(b)} && n=$((n+1))")
        undo.append(f"{b}\t{a}\t{m}\tkept={keep}")
        by_top[p.split("/", 1)[0]] += 1
        freed += size
out.append('echo "moved $n"')
with open("music-dupes-undo.tsv", "w", encoding="utf-8", errors="surrogateescape") as fh:
    fh.write("\n".join(undo) + "\n")
print("\n".join(out))
print(f"to move: {len(undo)} files, {freed / 1e9:.1f} GB; by folder: {dict(by_top.most_common())}", file=sys.stderr)
