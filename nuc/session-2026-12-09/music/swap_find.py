"""Read-only: find originals for Library items that swap_plan.py could not map ("no-original").

Their originals were binned by the 12-11 dupes/versions passes, so key the files in those #recycle folders
(not their Library/ subtrees, which are beets copies) with the same audio key as music_retire_plan.py
(payload size + sha1 of first 1 MB, tags skipped) and match them to the unmapped Library items.
Run in the beets container: python /config/swap_find.py
Appends to /config/swap-plan.tsv (item_id, library path, original) and /config/swap-extra.tsv; prints counts.
"""
import collections
import os
import sqlite3

src = open("/config/music_retire_plan.py", encoding="utf-8").read().split("lib = {}")[0]
exec(src)   # defines key(), files(), EXT without running the scan

done = {l.split("\t")[1] for l in open("/config/swap-plan.tsv", encoding="utf-8", errors="surrogateescape")}
db = sqlite3.connect("file:/config/library.db?mode=ro", uri=True)
want = {}
for i, p in db.execute("select id, path from items"):
    p = "/music/Library/" + (p.decode(errors="surrogateescape") if isinstance(p, bytes) else p)
    if p not in done and os.path.isfile(p):
        try:
            want.setdefault(key(p), []).append((i, p))
        except Exception:
            pass
print("unmapped library items keyed", sum(map(len, want.values())), flush=True)

found = collections.defaultdict(list)
n = 0
for top in ("/music/#recycle/dupes-2026-12-11", "/music/#recycle/versions-2026-12-11"):
    for p in files(top, {"Library", "@eaDir"}):
        if os.path.splitext(p)[1].lower() not in EXT:
            continue
        n += 1
        try:
            k = key(p)
        except Exception:
            continue
        if k in want:
            found[k].append(p)
print("recycle files keyed", n, flush=True)


def rank(p):
    return ("/YouTube Music/" in p, "Jason's Music" not in p, len(p))


c = collections.Counter()
with open("/config/swap-plan.tsv", "a", encoding="utf-8", errors="surrogateescape") as out, \
        open("/config/swap-extra.tsv", "a", encoding="utf-8", errors="surrogateescape") as ex:
    for k, its in want.items():
        cs = sorted(found.get(k, []), key=rank)
        for idx, (iid, lp) in enumerate(its):
            if idx < len(cs) and os.path.splitext(cs[idx])[1].lower() == os.path.splitext(lp)[1].lower():
                out.write(f"{iid}\t{lp}\t{cs[idx]}\n")
                c["swap-from-recycle"] += 1
            else:
                c["still-no-original"] += 1
        for e in cs[len(its):]:
            ex.write(f"0\t{its[0][1]}\t{e}\n")
            c["extra-in-recycle"] += 1
print(dict(c))
