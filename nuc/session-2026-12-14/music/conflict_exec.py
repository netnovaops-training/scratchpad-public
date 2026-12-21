"""Apply conflict-plan.json inside the music-sort container (/music = NAS Music share, /config = ~/music-sort).

Ticket P2-OPS-music-library-synology-drive-conflict-renames (2026-12-14).
- Each beets row whose file sits inside a Synology Drive _Conflict folder: the file moves back to the
  path beets expects. Rows that share copies (case twins like "ENERGY 52" / "Energy 52") get one copy each.
- Songs in _Conflict folders that beets never listed: restored to the clean path when no copy is there.
- Spare copies and the 71 _Conflict duplicate files: moved to
  /music/Originals-archive/Library-conflicts-2026-12-14 (hidden by .ndignore). Never #recycle, never deleted.
- Empty _Conflict folders are NOT removed here (Jason removes them, or approves a removal).
Every move is appended to /config/conflict-undo.tsv (dst<TAB>src). Run with --dry first.
"""
import hashlib
import json
import os
import re
import sys

DRY = "--dry" in sys.argv
L = "/music/Library"
A = "/music/Originals-archive/Library-conflicts-2026-12-14"
TAG = re.compile(r"_[A-Za-z0-9]+_[A-Za-z]{3}-\d\d-\d{6}-\d{4}_Conflict")

plan = json.load(open("/config/conflict-plan.json"))
undo = None if DRY else open("/config/conflict-undo.tsv", "a")
n = {"restore": 0, "restore_unlisted": 0, "archive": 0, "rename_orphan": 0, "skip_exists": 0}
claimed = set()


def mv(src, dst, kind):
    """Move src to dst unless dst exists (or another move already claimed it); log to the undo file."""
    if os.path.exists(dst) or dst in claimed:
        n["skip_exists"] += 1
        print("SKIP exists", dst)
        return
    claimed.add(dst)
    n[kind] += 1
    if DRY:
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    os.rename(src, dst)
    undo.write(f"{dst}\t{src}\n")
    undo.flush()


def size(q):
    return os.path.getsize(f"{L}/{q}")


for _, p, q in plan["relink"]:
    mv(f"{L}/{q}", f"{L}/{p}", "restore")

groups = {}
for _, p, hits in plan["unresolved_rows"]:
    # 42 rows on 12-14 are beets duplicates with the exact same path: one file per distinct path
    bucket = groups.setdefault(tuple(sorted(set(hits))), [])
    if p not in bucket:
        bucket.append(p)
for hits, ps in groups.items():
    hs = sorted(hits, key=size, reverse=True)
    for p, q in zip(ps, hs):
        mv(f"{L}/{q}", f"{L}/{p}", "restore")
    for q in hs[len(ps):]:
        mv(f"{L}/{q}", f"{A}/{q}", "archive")

used = {q for _, _, q in plan["relink"]} | {h for _, _, hh in plan["unresolved_rows"] for h in hh}
orphans = {}
for q in plan["dir_orphans"]:
    if q not in used:
        orphans.setdefault("/".join(TAG.sub("", x) for x in q.split("/")), []).append(q)
for clean, qs in orphans.items():
    qs = sorted(qs, key=size, reverse=True)
    d = f"{L}/{os.path.dirname(clean)}"
    have = os.path.isdir(d) and any(x.lower() == os.path.basename(clean).lower() for x in os.listdir(d))
    if not have:
        mv(f"{L}/{qs[0]}", f"{L}/{clean}", "restore_unlisted")
        qs = qs[1:]
    for q in qs:
        mv(f"{L}/{q}", f"{A}/{q}", "archive")

for f, _ in plan["dupe_files"]:
    mv(f"{L}/{f}", f"{A}/{f}", "archive")
for f, _ in plan["orphan_files"]:
    d, fn = os.path.split(f)
    mv(f"{L}/{f}", f"{L}/{d}/{TAG.sub('', fn)}", "rename_orphan")

print("DRY" if DRY else "DONE", n)
