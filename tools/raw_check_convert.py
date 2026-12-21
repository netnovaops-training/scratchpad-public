#!/usr/bin/env python3
"""raw_check_convert.py - photo library ticket: make a full-size JPG for each 'check' RAW (the RAW is the only
full-size copy of the shot), written next to the RAW in Synology Photos' space over SMB (P:).

Run (PC):  python D:\\scratchpad\\tools\\raw_check_convert.py ROWS.tsv LOG.jsonl [--minutes N]
ROWS.tsv:  the 'check' rows of NAS ~/t1014/raw-rule-plan.tsv (action, raw, jpg_match, size), NAS paths under
           /volume1/homes/jay/Photos/ (= P:\\ on the PC).
Writes:    P:\\<same folder>\\<stem>.jpg via raw_to_jpg.convert (LibRaw, camera WB, quality 95, EXIF dates/camera
           kept, file time = capture time). Never overwrites: a stem.jpg / stem.JPG / stem.jpeg already in that folder
           is logged as 'clash' and skipped. One JSON line per RAW in LOG ({"raw","jpg","size","how"} or "err"/"skip").
           Re-runs skip RAWs whose JPG exists, so it resumes after a --minutes stop.
The RAW is not touched here; holding it is a separate nas_move.py step that needs this JPG to exist.
OUTCOME 2026-12-01 (autopilot): written for the 802 'check' RAWs. Profiled on the NAS first: 569 have a
same-name JPG under 300 KB (Takeout thumbnails in Library/2008/2019/...), 233 a same-name JPG that is a different
2025 SnapBridge photo reusing the DSC_ number; none has a full-size twin, so converting loses nothing.
"""
import json
import os
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from raw_to_jpg import convert, exif_from_raw  # noqa: E402  reuse the 11-17 converter (104/109 converted ok)

NAS_ROOT = "/volume1/homes/jay/Photos/"
PC_ROOT = "P:/"


def pc_path(nas):
    """NAS path under Photos -> P:/ path (P: maps \\\\NAS\\home\\Photos since 11-24)."""
    assert nas.startswith(NAS_ROOT), nas
    return PC_ROOT + nas[len(NAS_ROOT):]


def capture_time(raw):
    """DateTimeOriginal from the RAW's EXIF as a datetime, or None."""
    v = exif_from_raw(raw).get_ifd(0x8769).get(0x9003)
    try:
        return datetime.strptime(str(v).strip("\x00 "), "%Y:%m:%d %H:%M:%S") if v else None
    except ValueError:
        return None


def main(argv):
    """Convert each row's RAW to a JPG beside it until done or --minutes runs out; print counts."""
    rows_file, log_file = argv[0], argv[1]
    stop_at = time.time() + 60 * float(argv[argv.index("--minutes") + 1]) if "--minutes" in argv else None
    rows = [ln.rstrip("\n").split("\t") for ln in open(rows_file, encoding="utf-8") if ln.strip()]
    ok = bad = there = clash = 0
    with open(log_file, "a", encoding="utf-8") as log:
        for _, raw_nas, _, _ in rows:
            raw = pc_path(raw_nas)
            folder, name = os.path.split(raw)
            stem = name.rsplit(".", 1)[0]
            jpg = f"{folder}/{stem}.jpg"
            if os.path.exists(jpg):  # SMB is case-blind: also true for stem.JPG
                there += 1  # ours from an earlier spurt, or a clash; the log tells which
                continue
            if os.path.exists(f"{folder}/{stem}.jpeg"):
                clash += 1
                log.write(json.dumps({"raw": raw, "skip": "clash .jpeg"}) + "\n")
                continue
            if stop_at and time.time() > stop_at:
                break
            rec = {"raw": raw, "jpg": jpg}
            try:
                rec["size"], rec["how"] = convert(raw, jpg, capture_time(raw))
                ok += 1
            except Exception as e:  # noqa: BLE001  log it, carry on with the next file
                rec["err"] = f"{type(e).__name__}: {e}"[:300]
                bad += 1
            log.write(json.dumps(rec, ensure_ascii=False) + "\n")
            log.flush()
    left = len(rows) - ok - bad - there - clash
    print(f"converted {ok}, errors {bad}, jpg already there {there}, clash {clash}, left {left}, of {len(rows)}")


if __name__ == "__main__":
    main(sys.argv[1:])
