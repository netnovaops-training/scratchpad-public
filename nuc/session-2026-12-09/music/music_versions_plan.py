#!/usr/bin/env python3
"""music_versions_plan.py - list "same song, other version" copies in Navidrome (12-11, Jason: "There is also a version diff").
Read-only: opens the Navidrome DB with mode=ro and writes a review list; moves nothing.
Same song = same title + artist (case-insensitive) + length rounded to 2 s. Best copy kept: lossless (flac/wav/aiff/alac)
first, then higher bitrate, then folder order (main libraries before backups), then shortest path.
Usage on the Pi: sudo python3 music_versions_plan.py DB OUT.tsv
OUT.tsv: action<TAB>group<TAB>suffix<TAB>kbps<TAB>MB<TAB>path   (action = keep | move | upgrade: a better copy than the one in Jason's Music, kept for Jason to decide)"""
import collections, sqlite3, sys

LOSSLESS = {"flac", "wav", "aiff", "aif", "alac", "ape", "wv"}
ORDER = ["Jason's Music", "YouTube Music", "Library", "Mom's Music", "mom", "Jasons Personal Selection",
         "Jasons Personal Selection_1", "music backup", "SynologyDrive"]


def score(r):
    path, suffix, kbps = r[0], (r[1] or "").lower(), r[2] or 0
    top = path.split("/", 1)[0]
    return (0 if suffix in LOSSLESS else 1, -kbps, ORDER.index(top) if top in ORDER else 5, len(path), path)


db, out = sys.argv[1], sys.argv[2]
c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
groups = collections.defaultdict(list)
for path, suffix, kbps, size, title, artist, dur in c.execute(
        "select path, suffix, bit_rate, size, title, artist, duration from media_file where missing=0"):
    if not (title or "").strip():
        continue
    groups[((title or "").strip().lower(), (artist or "").strip().lower(), round((dur or 0) / 2))].append(
        (path, suffix, kbps, size))
rows, moves, mb, by_top = [], 0, 0.0, collections.Counter()
for gi, (k, items) in enumerate(sorted((k, v) for k, v in groups.items() if len(v) > 1)):
    items.sort(key=score)
    # Jason's Music is the beets-managed main library: its copies never move. When it holds the song, the best
    # outside copy that beats it stays too, marked "upgrade" for Jason to decide; every other outside copy moves.
    jm = [r for r in items if r[0].startswith("Jason's Music/")]
    keep = set(map(id, jm or items[:1]))
    if jm and score(items[0]) < score(jm[0]):
        keep.add(id(items[0]))
    for i, r in enumerate(items):
        path, suffix, kbps, size = r
        act = ("upgrade" if jm and r is items[0] and r not in jm else "keep") if id(r) in keep else "move"
        rows.append(f"{act}\t{gi}\t{suffix}\t{kbps}\t{(size or 0) / 1e6:.1f}\t{path}")
        if act == "move":
            moves += 1
            mb += (size or 0) / 1e6
            by_top[path.split("/", 1)[0]] += 1
with open(out, "w", encoding="utf-8", errors="surrogateescape") as fh:
    fh.write("action\tgroup\tsuffix\tkbps\tMB\tpath\n" + "\n".join(rows) + "\n")
print(f"songs with 2+ versions: {len({r.split(chr(9))[1] for r in rows})}; copies to move: {moves} ({mb / 1e3:.1f} GB); "
      f"by folder: {dict(by_top.most_common())}")
