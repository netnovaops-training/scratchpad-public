"""Plan (dry run) for Synology Drive _Conflict cleanup in Music/Library.

Ticket P2-OPS-music-library-synology-drive-conflict-renames (2026-12-14).
Reads only: the read-only NAS mount and library.db (mode=ro). Writes ~/music-sort/conflict-plan.json.
Found 12-14: 250 _Conflict folders (205 songs, 55 empty), 72 _Conflict files, 181 beets rows pointing into
_Conflict folders (Drive renamed folders that differ only by case, e.g. Atb vs ATB, when syncing to Windows).
"""
import collections
import json
import os
import re
import sqlite3

ROOT = "/mnt/vault/abyss-mounts/nas/music"
TAG = re.compile(r"_[A-Za-z0-9]+_[A-Za-z]{3}-\d\d-\d{6}-\d{4}_Conflict")

db = sqlite3.connect("file:/home/user/music-sort/library.db?mode=ro", uri=True)
rows = [(i, p.decode() if isinstance(p, bytes) else p) for i, p in db.execute("select id, path from items")]
known = {p for _, p in rows}

conf_dirs, conf_files = [], []
for d, ds, fs in os.walk(ROOT):
    for x in ds:
        if TAG.search(x):
            conf_dirs.append(os.path.relpath(os.path.join(d, x), ROOT))
    for x in fs:
        if TAG.search(x) and not TAG.search(os.path.relpath(d, ROOT)):
            conf_files.append(os.path.relpath(os.path.join(d, x), ROOT))

top = [c for c in conf_dirs if not any(c.startswith(o + "/") for o in conf_dirs)]
inside = {}
for cd in top:
    for d, _, fs in os.walk(os.path.join(ROOT, cd)):
        for f in fs:
            q = os.path.relpath(os.path.join(d, f), ROOT)
            key = "/".join(TAG.sub("", x) for x in q.split("/")).lower()
            bucket = inside.setdefault(key, [])
            if q not in bucket:
                bucket.append(q)

plan = {"relink": [], "unresolved_rows": [], "dupe_files": [], "orphan_files": [], "dir_orphans": []}
used = set()
for i, p in rows:
    if os.path.exists(os.path.join(ROOT, p)):
        continue
    hit = inside.get(p.lower(), [])
    if len(hit) == 1:
        plan["relink"].append([i, p, hit[0]])
        used.add(hit[0])
    else:
        plan["unresolved_rows"].append([i, p, hit])
for v in inside.values():
    plan["dir_orphans"] += [q for q in v if q not in used]
for f in conf_files:
    d, fn = os.path.split(f)
    base = TAG.sub("", fn)
    sib = [x for x in os.listdir(os.path.join(ROOT, d)) if x.lower() == base.lower() and not TAG.search(x)]
    target = "dupe_files" if sib and os.path.join(d, sib[0]) in known else "orphan_files"
    plan[target].append([f, sib[0] if sib else ""])

names = collections.defaultdict(set)
for x in os.listdir(os.path.join(ROOT, "Singles")):
    c = TAG.sub("", x)
    names[c.lower()].add(c)
plan["case_variants"] = sorted(sorted(v) for v in names.values() if len(v) > 1)
plan["conf_dirs"] = conf_dirs
json.dump(plan, open("/home/user/music-sort/conflict-plan.json", "w"), ensure_ascii=False, indent=1)
print({k: len(v) for k, v in plan.items()})
