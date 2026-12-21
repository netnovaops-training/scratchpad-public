#!/usr/bin/env python3
"""mb_keep_ops.py - photo library ticket: Jason's choice A (2026-12-02) for Library/MobileBackup duplicates.

Keep the MobileBackup copy (the phone app's live backup folder is never touched) and hold the Library copy.
Run ON the NAS (Python 3.8). Read-only: writes only the ops file for nas_move.py.
Usage: python3 ~/t1014/mb_keep_ops.py dupe-sha.jsonl OPS-OUT.jsonl HOLD_ROOT
For every (sha256, size) group from nas_sha.py that has at least one Photos/MobileBackup path and at least one
Photos/Library path: each Library path becomes one op, src = that Library file, dst = HOLD_ROOT/<path under
/volume1/homes/jay/>, need = the MobileBackup copy (shortest path), sizes stat'ed now. nas_move.py re-checks
both before each move and refuses the op if anything changed. Files gone since the hash run are skipped.
Undo: python3 ~/t1014/nas_restore.py JOURNAL.jsonl.
OUTCOME: see the session README, "Photo library" (MobileBackup step).
"""
import json
import os
import sys
from collections import defaultdict

ROOT = "/volume1/homes/jay/Photos/"
HOME = "/volume1/homes/jay/"
LIB, MB = ROOT + "Library/", ROOT + "MobileBackup/"


def main(argv):
    """Build ops, print counts."""
    src, out, hold = argv[0], argv[1], argv[2].rstrip("/") + "/"
    groups = defaultdict(list)
    with open(src, encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if not str(r["h"]).startswith("ERROR"):
                groups[(r["h"], r["s"])].append(r["p"])
    n, gb, skipped = 0, 0, {"missing": 0, "size-differs": 0, "no-mb-left": 0}
    with open(out, "w", encoding="utf-8") as fo:
        for (_h, s), ps in groups.items():
            mbs = sorted((p for p in ps if p.startswith(MB) and os.path.exists(p)), key=lambda p: (len(p), p))
            libs = [p for p in ps if p.startswith(LIB)]
            if not libs or not any(p.startswith(MB) for p in ps):
                continue
            if not mbs:
                skipped["no-mb-left"] += 1
                continue
            keep = mbs[0]
            ks = os.path.getsize(keep)
            for p in libs:
                if not os.path.exists(p):
                    skipped["missing"] += 1
                    continue
                rs = os.path.getsize(p)
                if rs != ks or rs != s:
                    skipped["size-differs"] += 1
                    continue
                n += 1
                gb += rs
                fo.write(json.dumps({"n": n, "act": "hold-lib-dupe-of-mb", "src": p, "dst": hold + p[len(HOME):],
                                     "size": rs, "need": keep, "need_size": ks}, ensure_ascii=False) + "\n")
    print(f"ops {n} ({gb / 1e9:.1f} GB); not written: {skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
