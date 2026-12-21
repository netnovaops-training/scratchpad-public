"""Read-only: plan the swap of ORIGINAL files into the beets Library in place of the copies.

Jason 2026-12-13: one tree of originals, no copies, no duplicates; YouTube files are kept and marked as YouTube.
Run in the beets container: python /config/swap_plan.py
Sources of "original -> Library copy":
  retire-plan-part1.tsv  proven rows; those originals now sit in #recycle/naming-retire-2026-12-13 (retire-undo-part1.tsv)
  retire-plan-part2.tsv  proven rows; originals still in place
  srclog.tsv             beets copy log (YouTube import + playlist adds)
Writes /config/swap-plan.tsv: item_id, library path, chosen original (current location), why
       /config/swap-extra.tsv: extra originals of the same song (dedupe candidates; YouTube ones are kept, not binned)
"""
import collections
import os
import sqlite3

RECYCLE1 = "/music/#recycle/naming-retire-2026-12-13/"


def rows(p):
    with open(p, encoding="utf-8", errors="surrogateescape") as f:
        for l in f:
            yield l.rstrip("\n").split("\t")


cands = collections.defaultdict(list)   # library abs path -> [original current path]
for st, src, cp in rows("/config/retire-plan-part1.tsv"):
    if st == "proven":
        cands[cp].append(RECYCLE1 + src[len("/music/"):])
for st, src, cp in rows("/config/retire-plan-part2.tsv"):
    if st == "proven":
        cands[cp].append(src)
for r in rows("/config/srclog.tsv"):
    if len(r) == 2:
        cands[r[1]].append(r[0])

db = sqlite3.connect("file:/config/library.db?mode=ro", uri=True)
items = {}
for i, p in db.execute("select id, path from items"):
    p = p.decode(errors="surrogateescape") if isinstance(p, bytes) else p
    items["/music/Library/" + p] = i


def rank(p):
    """Prefer a non-YouTube original, then one in Jason's Music, then shortest path."""
    return ("/YouTube Music/" in p, "Jason's Music" not in p, len(p))


stat = collections.Counter()
with open("/config/swap-plan.tsv", "w", encoding="utf-8", errors="surrogateescape") as out, \
        open("/config/swap-extra.tsv", "w", encoding="utf-8", errors="surrogateescape") as ex:
    for lp, iid in items.items():
        cs = sorted({c for c in cands.get(lp, []) if os.path.isfile(c)}, key=rank)
        if not cs:
            stat["no-original"] += 1
            continue
        if os.path.splitext(cs[0])[1].lower() != os.path.splitext(lp)[1].lower():
            stat["ext-differs"] += 1
            continue
        stat["swap"] += 1
        stat["swap-youtube" if "/YouTube Music/" in cs[0] else "swap-other"] += 1
        out.write(f"{iid}\t{lp}\t{cs[0]}\n")
        for e in cs[1:]:
            stat["extra-youtube-keep" if "/YouTube Music/" in e else "extra-dupe"] += 1
            ex.write(f"{iid}\t{lp}\t{e}\n")
    stat["library-items"] = len(items)
    stat["library-missing-file"] = sum(not os.path.isfile(p) for p in items)
print(dict(stat))
