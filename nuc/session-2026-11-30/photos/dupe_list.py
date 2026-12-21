#!/usr/bin/env python3
"""dupe_list.py - P1-BAK-photo-library: list files under /volume1/homes/jay/Photos that share a byte size with
another file (the only ones that can be duplicates), for nas_sha.py to hash. Run ON the NAS (Python 3.8). Read-only.

Why: 2026-12-01 the Photos folder is 718 GB, not the 395 GB verified on 11-24. Library (392 GB, the 11-24 master),
MobileBackup (136 GB, phone backups), PhotoLibrary (136 GB, dated 09-19), 2018 (25 GB), Nikon (24 GB) and 430 loose
files sit side by side, so the same photo is likely stored 2-3 times. Hashing only same-size files keeps the run short.
Usage: python3 dupe_list.py ROOT OUT.jsonl     (skips @eaDir thumbnails and #recycle)
OUTCOME: see the session README, "Photo library".
"""
import json
import os
import sys
from collections import defaultdict


def main() -> int:
    """Walk ROOT, group by size, write every path whose size occurs more than once; print the totals."""
    root, out = sys.argv[1], sys.argv[2]
    by_size = defaultdict(list)
    total = 0
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in ("@eaDir", "#recycle")]
        for f in files:
            p = os.path.join(d, f)
            try:
                s = os.path.getsize(p)
            except OSError:
                continue
            if s == 0:
                continue
            by_size[s].append(p)
            total += 1
    n = 0
    with open(out, "w") as fh:
        for s, ps in by_size.items():
            if len(ps) > 1:
                for p in ps:
                    fh.write(json.dumps(p) + "\n")
                    n += 1
    print(f"files {total}, same-size candidates {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
