#!/usr/bin/env python3
"""sample_rehash.py - re-hash a random sample of nas_move.py ops: src and need must still be byte-identical.

Run ON the NAS (Python 3.8). Read-only. Usage: python3 sample_rehash.py OPS.jsonl N [--after]
--after: hash dst (the held file) instead of src, for the check after the move.
OUTCOME: used for the 2026-12-02 MobileBackup step (before and after the move).
"""
import hashlib
import json
import random
import sys


def sha(p):
    """SHA-256 of one file."""
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main(argv):
    """Sample, hash, print mismatches and a total."""
    ops = [json.loads(l) for l in open(argv[0], encoding="utf-8") if l.strip()]
    k = "dst" if "--after" in argv else "src"
    random.seed(20261202)
    bad = 0
    sample = random.sample(ops, min(int(argv[1]), len(ops)))
    for o in sample:
        if sha(o[k]) != sha(o["need"]):
            bad += 1
            print("MISMATCH", o[k])
    print(f"{k} vs need: {len(sample) - bad}/{len(sample)} identical")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
