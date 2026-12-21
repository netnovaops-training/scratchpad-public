#!/usr/bin/env python3
"""raw_hold_ops.py - photo library ticket: turn raw-rule-plan.tsv hold rows into nas_move.py ops. Run ON the NAS.

Usage: python3 ~/t1014/raw_hold_ops.py raw-rule-plan.tsv ops-4-raw-hold.jsonl HOLD_ROOT
Only actions hold-samedir and hold-samedate become ops (RAW with a proven same-name JPG: same folder, or same
capture time to the second). 'check' and 'convert' rows are never written here.
Each op: src = the RAW, dst = HOLD_ROOT/<path under /volume1/homes/jay/>, need = the JPG that stays, both sizes
stat'ed now; nas_move.py re-checks them before each move. Read-only: writes only the ops file.
OUTCOME 2026-12-01 (autopilot): written after the RAW dry run (1,252 hold rows; JPG twins min 0.84 MB,
median 12.4 MB, so none is a thumbnail).
"""
import json
import os
import sys

HOME = "/volume1/homes/jay/"
HOLD_ACTS = {"hold-samedir", "hold-samedate"}


def main(argv):
    """Write one op per provable RAW+JPG pair; print counts."""
    plan, out, hold = argv[0], argv[1], argv[2].rstrip("/") + "/"
    n, gb, missing = 0, 0, 0
    with open(plan, encoding="utf-8") as fh, open(out, "w", encoding="utf-8") as fo:
        next(fh)  # header
        for line in fh:
            act, raw, jpg, _ = line.rstrip("\n").split("\t")
            if act not in HOLD_ACTS:
                continue
            if not (os.path.exists(raw) and os.path.exists(jpg)):
                missing += 1
                continue
            n += 1
            rs = os.path.getsize(raw)
            fo.write(json.dumps({"n": n, "act": "hold-raw", "src": raw, "dst": hold + raw[len(HOME):],
                                 "size": rs, "need": jpg, "need_size": os.path.getsize(jpg)},
                                ensure_ascii=False) + "\n")
            gb += rs
    print(f"ops {n} ({gb / 1e9:.1f} GB); missing {missing}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
