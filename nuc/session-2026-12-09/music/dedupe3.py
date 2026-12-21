#!/usr/bin/env python3
"""dedupe3.py - third music dedupe, by each FILE'S OWN recording tag (2026-12-09, AFK run).

Why: the Navidrome spot check (Tame Impala "Let It Happen" x3, same bitrate) showed beets' library.db sometimes holds
a different mb_trackid than the file's tag, so dedupe_now.sh (DB-based) planned 0 while Navidrome counted 1,029
extra Library files. Jason 12-09: "Yes, dedupe + delete" (plan, hold, drill + keeper check, delete).
Same rules as dedupe 1/2: duplicate = same MusicBrainz recording id AND length within 3 s; keep the best:
FLAC/ALAC first, then highest bitrate, then a copy inside an album (not Library/Singles), then the shorter path.
Files under Library that beets does not know (orphans) take part too (DB id -1: moved, no DB row to drop).
Runs in the music-sort image with mutagen:  python - plan|apply|dbdrop < dedupe3.py
  plan   -> /w/dedupe3-plan.tsv (id, recid, rel path of the extra, rel path of its keeper) + counts; changes nothing
  apply  -> moves each extra /music/Library/<rel> -> /music/to-delete-dedupe3/duplicates/<rel>; log /w/dedupe3-moved.tsv
  dbdrop -> drops the moved rows from library.db via the beets API (remove(delete=False): no file is touched)
"""
import os
import sys

import mutagen

LIB, HOLD, TOL = "/music/Library", "/music/to-delete-dedupe3/duplicates", 3.0
AUD = (".mp3", ".flac", ".m4a", ".ogg", ".opus", ".wav", ".aac")


def files():
    import sqlite3
    c = sqlite3.connect("file:/w/library.db?mode=ro", uri=True)
    known = {}
    for i, p in c.execute("select id, path from items"):
        p = p.decode("utf-8", "surrogateescape") if isinstance(p, bytes) else p
        known[os.path.relpath(p if p.startswith("/") else os.path.join(LIB, p), LIB)] = i
    for d, _, fs in os.walk(LIB):
        for f in fs:
            if f.lower().endswith(AUD):
                rel = os.path.relpath(os.path.join(d, f), LIB)
                yield known.get(rel, -1), rel


def info(rel):
    try:
        m = mutagen.File(os.path.join(LIB, rel))
        e = mutagen.File(os.path.join(LIB, rel), easy=True)
    except Exception:
        return None
    if not m or not e:
        return None
    rid = (e.get("musicbrainz_trackid") or [""])[0]
    lossless = type(m).__name__ in ("FLAC", "WAVE") or getattr(m.info, "codec", "") == "alac"
    return rid, float(m.info.length or 0), lossless, int(getattr(m.info, "bitrate", 0) or 0)


def rank(x):
    _id, rel, (_rid, _len, lossless, br) = x
    return (not lossless, -br, rel.startswith("Singles/"), len(rel))


def plan():
    groups, n, noid = {}, 0, 0
    for i, rel in files():
        n += 1
        inf = info(rel)
        if not inf or not inf[0]:
            noid += 1
            continue
        groups.setdefault(inf[0], []).append((i, rel, inf))
    rows = []
    for rid, g in groups.items():
        g = sorted(g, key=rank)
        while g:
            keep, rest = g[0], g[1:]
            same = [x for x in rest if abs(x[2][1] - keep[2][1]) <= TOL]
            rows += [(x[0], rid, x[1], keep[1]) for x in same]
            g = [x for x in rest if x not in same]
    with open("/w/dedupe3-plan.tsv", "w", encoding="utf-8", errors="surrogateescape") as o:
        for r in rows:
            o.write("\t".join(map(str, r)) + "\n")
    print(f"library files {n} | no recording tag {noid} | extras to move {len(rows)} "
          f"| orphans among extras {sum(r[0] == -1 for r in rows)} | left {n - len(rows)}")
    for r in rows[:: max(1, len(rows) // 8)][:8]:
        print("  extra:", r[2], "| keep:", r[3])


def apply():
    import shutil
    moved = missing = 0
    with open("/w/dedupe3-moved.tsv", "a", encoding="utf-8", errors="surrogateescape") as log:
        for line in open("/w/dedupe3-plan.tsv", encoding="utf-8", errors="surrogateescape"):
            i, rid, rel, keep = line.rstrip("\n").split("\t")
            src, dst = os.path.join(LIB, rel), os.path.join(HOLD, rel)
            if not os.path.exists(src) or not os.path.exists(os.path.join(LIB, keep)):
                missing += 1
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
            log.write(f"{i}\t{rel}\t{keep}\n")
            moved += 1
    print("moved", moved, "skipped", missing)


def dbdrop():
    from beets.library import Library
    lib, n = Library("/w/library.db", LIB), 0
    with lib.transaction():
        for line in open("/w/dedupe3-moved.tsv", encoding="utf-8", errors="surrogateescape"):
            i = int(line.split("\t", 1)[0])
            item = lib.get_item(i) if i > 0 else None
            if item is not None:
                item.remove(delete=False, with_album=True)
                n += 1
    print("db rows removed", n)


if __name__ == "__main__":
    {"plan": plan, "apply": apply, "dbdrop": dbdrop}[sys.argv[1]]()
