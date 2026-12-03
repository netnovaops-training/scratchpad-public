#!/usr/bin/env python3
"""dupe_hold_ops.py - P1-BAK-photo-library: turn dupe-plan.tsv (keep<TAB>remove) into nas_move.py ops. Run ON the NAS.

Usage: python3 ~/t1014/dupe_hold_ops.py dupe-plan.tsv ops-3-hold.jsonl HOLD_ROOT [--skip-top MobileBackup ...]
Each removable copy becomes one op: src = the duplicate, dst = HOLD_ROOT/<path under /volume1/homes/jay/>,
need = the copy that stays (keeper), with both sizes stat'ed now; nas_move.py re-checks them before each move.
Copies whose top folder under Photos is in --skip-top are left out (MobileBackup = the live phone-backup folder:
whether the phone app re-uploads a file removed there is unknown, so it waits for Jason).
Pairs where keep and remove sizes differ now, or a file is gone, are skipped and counted, never written.
Read-only: writes only the ops file. HOLD_ROOT must sit in the homes share (same btrfs subvolume) so moves are renames.
OUTCOME 2026-12-01 (autopilot): written for the hold step after the 09:31 dry run (35,883 removable, 0 hash errors).
"""
import json
import os
import sys

ROOT = "/volume1/homes/jay/Photos/"
HOME = "/volume1/homes/jay/"


def top(p):
    """Top folder under Photos, or '(loose)' for files at the top level (same rule as dupe_report.py)."""
    rest = p[len(ROOT):] if p.startswith(ROOT) else p
    return rest.split("/", 1)[0] if "/" in rest else "(loose)"


def main(argv):
    """Build the ops list and print counts by top folder."""
    plan, out, hold = argv[0], argv[1], argv[2].rstrip("/") + "/"
    skip = set()
    i = 3
    while i < len(argv):
        if argv[i] == "--skip-top":
            skip.add(argv[i + 1])
            i += 2
        else:
            raise SystemExit("unknown arg " + argv[i])
    n = 0
    counts = {"skipped-folder": 0, "missing": 0, "size-differs": 0}
    by_top, gb = {}, 0
    with open(plan, encoding="utf-8") as fh, open(out, "w", encoding="utf-8") as fo:
        for line in fh:
            keep, rm = line.rstrip("\n").split("\t")
            t = top(rm)
            if t in skip:
                counts["skipped-folder"] += 1
                continue
            if not (os.path.exists(keep) and os.path.exists(rm)):
                counts["missing"] += 1
                continue
            ks, rs = os.path.getsize(keep), os.path.getsize(rm)
            if ks != rs:
                counts["size-differs"] += 1
                continue
            n += 1
            fo.write(json.dumps({"n": n, "act": "hold-dupe", "src": rm, "dst": hold + rm[len(HOME):],
                                 "size": rs, "need": keep, "need_size": ks}, ensure_ascii=False) + "\n")
            by_top[t] = by_top.get(t, 0) + 1
            gb += rs
    print(f"ops {n} ({gb / 1e9:.1f} GB); not written: {counts}")
    for t, c in sorted(by_top.items(), key=lambda x: -x[1]):
        print(f"  {t:<14} {c}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
