"""holding_purge.py (2026-12-19): delete held JPG originals 7 days after their WebP replaced them.

Jason, 2026-12-19: "delete the originals after 7 days". Runs daily (Windows task "Photos holding purge").
Reads M:\\photo-convert\\manifest.csv (written by webp_convert.py). For each "converted" row older than 7 days:
  - the WebP must still be in Photos with the exact byte size recorded at conversion, else the original is KEPT;
  - only then the original (and its .xmp) in _originals-holding is deleted.
Each deletion is logged to M:\\photo-convert\\purged.csv. Never touches Photos itself.
Usage: python holding_purge.py [--dry-run] [--days 7]
"""
import argparse, csv, datetime, os

LIB = r"\\192.168.1.68\home\Photos"
HOLD = r"\\192.168.1.68\home\_originals-holding\Photos"
WORK = r"M:\photo-convert"
MANIFEST = os.path.join(WORK, "manifest.csv")
PURGED = os.path.join(WORK, "purged.csv")


def inside(base, rel):
    p = os.path.normpath(os.path.join(base, rel))
    return p if p.startswith(base + os.sep) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cutoff = datetime.datetime.now() - datetime.timedelta(days=a.days)
    done = set()
    if os.path.exists(PURGED):
        done = {r["rel"] for r in csv.DictReader(open(PURGED, encoding="utf-8"))}
    new = not os.path.exists(PURGED)
    out = open(PURGED, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(out, ["time", "rel", "result", "freed_bytes"])
    if new and not a.dry_run:
        w.writeheader()
    counts, freed = {}, 0
    rows = []   # (row, replacement extension, replacement size field); 12-20: videos from video_h264.py too
    for path, ext, field in ((MANIFEST, ".webp", "webp_bytes"), (os.path.join(WORK, "video-manifest.csv"), ".mp4", "new_bytes")):
        if os.path.exists(path):
            rows += [(r, ext, field) for r in csv.DictReader(open(path, encoding="utf-8"))]
    size = 0
    for r, ext, field in rows:
        if r["status"] != "converted" or r["rel"] in done:
            continue
        if datetime.datetime.fromisoformat(r["time"]) > cutoff:
            continue
        orig, webp = inside(HOLD, r["rel"]), inside(LIB, os.path.splitext(r["rel"])[0] + ext)
        if not orig or not webp:
            result = "bad-path"
        elif not os.path.exists(orig):
            result = "already-gone"
        elif not os.path.exists(webp) or os.path.getsize(webp) != int(r[field]):
            result = "kept-webp-missing-or-changed"
        else:
            size = os.path.getsize(orig)
            if not a.dry_run:
                os.remove(orig)
                if os.path.exists(orig + ".xmp"):
                    os.remove(orig + ".xmp")
            result, freed = "deleted", freed + size
        counts[result] = counts.get(result, 0) + 1
        if not a.dry_run and result != "kept-webp-missing-or-changed":
            w.writerow(dict(time=datetime.datetime.now().isoformat(timespec="seconds"), rel=r["rel"],
                            result=result, freed_bytes=size if result == "deleted" else 0))
    print(datetime.datetime.now().isoformat(timespec="seconds"), counts,
          f"freed {freed/1e9:.3f} GB", "(dry run)" if a.dry_run else "")


if __name__ == "__main__":
    main()
