#!/usr/bin/env python3
"""conv_dupe_ops.py - photo library ticket: hold the RAW->JPG conversions that duplicate a camera JPG.

Run ON the NAS (python 3.8):
    python3 ~/t1014/conv_dupe_ops.py CHECK.json OPS-OUT.jsonl
    python3 ~/t1014/nas_move.py OPS-OUT.jsonl JOURNAL.jsonl          (does the moves, journaled)
    undo: python3 ~/t1014/nas_restore.py JOURNAL.jsonl
CHECK.json = converted-twin-check.json written by the 2026-12-01 restore drill: one row per JPG made by
raw_check_convert.py, with "twin" = a camera JPG in Library with the same name stem and the same EXIF
DateTimeOriginal (to the second). Only rows with a twin become ops. Each op moves the converted JPG to
/volume1/homes/jay/_photo-hold-2026-12-01/converted-dupes/<path under homes/jay>, with need = the twin, so
nas_move.py refuses the op if the twin is gone or changed size. A separate converted-dupes/ subfolder is used
because 20 of the converted JPGs sit on paths whose earlier dupe is already held at the plain hold path.

OUTCOME 2026-12-01 (autopilot): the restore drill found that 795 of the 796 JPGs converted at 14:28 from the
'check' RAWs have a full-size camera JPG twin at Library/2008/2019/MM/<stem>(1).jpg (the 11-24 merge added
"(1)"); the 14:28 profile looked for exact names only and saw just the ~100 KB Takeout thumbnails. So the RAW
was never the only full-size copy, and the conversions are duplicates. Result of the move: see ticket History.
"""
import json
import os
import sys

HOME = "/volume1/homes/jay/"
HOLD = HOME + "_photo-hold-2026-12-01/converted-dupes/"


def main(argv):
    """Write one nas_move.py op per converted JPG that has a proven twin."""
    rows = json.load(open(argv[0], encoding="utf-8"))
    n = 0
    with open(argv[1], "w", encoding="utf-8") as out:
        for r in rows:
            if not r.get("twin"):
                continue
            n += 1
            src, need = HOME + r["converted"], HOME + r["twin"]
            out.write(json.dumps({"n": n, "act": "hold-converted-dupe", "src": src,
                                  "dst": HOLD + r["converted"], "size": os.path.getsize(src),
                                  "need": need, "need_size": os.path.getsize(need)}) + "\n")
    print("ops", n)


if __name__ == "__main__":
    main(sys.argv[1:])
