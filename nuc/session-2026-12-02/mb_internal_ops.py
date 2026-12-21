#!/usr/bin/env python3
"""mb_internal_ops.py - photo library: duplicates INSIDE Photos/MobileBackup (Jason 2026-12-02: "remove" them).

Run ON the NAS (Python 3.8). Read-only except the ops file. Usage:
  python3 ~/t1014/mb_internal_ops.py dupe-sha.jsonl ops-8-mb-internal.jsonl HOLD_ROOT
Groups from nas_sha.py (12-01) whose surviving copies are all under MobileBackup: keep the shortest path (then
alphabetical), every other copy becomes a nas_move.py op into HOLD_ROOT/mobilebackup-internal-dupes/<path>.
Because the hashes are a day old, keeper and copy are RE-HASHED now (sha256) and only written when identical.
Undo: python3 ~/t1014/nas_restore.py JOURNAL.jsonl.
"""
import hashlib
import json
import os
import sys
from collections import defaultdict

HOME = "/volume1/homes/jay/"
MB = HOME + "Photos/MobileBackup/"


def sha(p):
    """sha256 of a file."""
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main(argv):
    """Build ops; print counts."""
    src, out, hold = argv[0], argv[1], argv[2].rstrip("/") + "/mobilebackup-internal-dupes/"
    g = defaultdict(list)
    with open(src, encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if not str(r["h"]).startswith("ERROR"):
                g[(r["h"], r["s"])].append(r["p"])
    n, total, skip = 0, 0, defaultdict(int)
    with open(out, "w", encoding="utf-8") as fo:
        for (h, s), ps in g.items():
            ex = sorted((p for p in ps if os.path.exists(p)), key=lambda p: (len(p), p))
            if len(ex) < 2 or not all(p.startswith(MB) for p in ex):
                continue
            keep = ex[0]
            kh, ks = sha(keep), os.path.getsize(keep)
            if kh != h:
                skip["keeper-changed"] += 1
                continue
            for p in ex[1:]:
                if os.path.getsize(p) != ks or sha(p) != kh:
                    skip["copy-differs"] += 1
                    continue
                n += 1
                total += ks
                fo.write(json.dumps({"n": n, "act": "hold-mb-internal-dupe", "src": p, "dst": hold + p[len(HOME):],
                                     "size": ks, "need": keep, "need_size": ks}, ensure_ascii=False) + "\n")
    print(f"ops {n} ({total / 1e9:.2f} GB); skipped {dict(skip)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
