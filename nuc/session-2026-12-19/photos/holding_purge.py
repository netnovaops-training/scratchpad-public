"""holding_purge.py (2026-12-19): delete held JPG originals 7 days after their WebP replaced them.

Jason, 2026-12-19: "delete the originals after 7 days". Runs daily (Windows task "Photos holding purge").
Reads M:\\photo-convert\\manifest.csv (written by webp_convert.py). For each "converted" row older than 7 days:
  - the WebP must still be in Photos with the exact byte size recorded at conversion, else the original is KEPT;
  - only then the original (and its .xmp) in _originals-holding is deleted.
Each deletion is logged to M:\\photo-convert\\purged.csv. Never touches Photos itself.
2026-12-21 (Jason: purge only "when everything from the original is complete"): an original is deleted only when
metadata_reconcile.py's last row for it is complete/fixed. A "fixed" copy was rewritten (metadata copied in), so its
size no longer matches the conversion record; the reconcile re-read stands in for the size check there.
Usage: python holding_purge.py [--dry-run] [--days 7]
"""
import sys, argparse, csv, datetime, os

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
    # 2026-12-21 (Phototag design): keep originals of NSFW-flagged photos (owner review / tamper evidence).
    # Matched by path without extension, so it holds before (.jpg) and after (.webp) conversion.
    qf = r"M:\phototag\data\quarantine_paths.txt"
    if not os.path.exists(qf):
        sys.exit("quarantine list missing: Phototag writer down? purging nothing")
    keep = {os.path.splitext(l.split("\t")[0].strip().replace("/", os.sep))[0].lower()
            for l in open(qf, encoding="utf-8") if l.strip() and not l.startswith("#")}
    recon = {}
    rp = os.path.join(WORK, "metadata-reconcile.csv")
    if os.path.exists(rp):
        for x in csv.DictReader(open(rp, encoding="utf-8")):
            recon[x["rel"]] = x["status"]
    for r, ext, field in rows:
        if r["status"] != "converted" or r["rel"] in done:
            continue
        if os.path.splitext(r["rel"])[0].lower() in keep:
            continue
        if datetime.datetime.fromisoformat(r["time"]) > cutoff:
            continue
        orig, webp = inside(HOLD, r["rel"]), inside(LIB, os.path.splitext(r["rel"])[0] + ext)
        if not orig or not webp:
            result = "bad-path"
        elif not os.path.exists(orig):
            result = "already-gone"
        elif recon.get(r["rel"]) not in ("complete", "fixed"):
            result = "kept-metadata-not-confirmed"
        elif not os.path.exists(webp) or (recon[r["rel"]] == "complete" and os.path.getsize(webp) != int(r[field])):
            result = "kept-webp-missing-or-changed"
        else:
            size = os.path.getsize(orig)
            if not a.dry_run:
                os.remove(orig)
                if os.path.exists(orig + ".xmp"):
                    os.remove(orig + ".xmp")
            result, freed = "deleted", freed + size
        counts[result] = counts.get(result, 0) + 1
        if not a.dry_run and result not in ("kept-webp-missing-or-changed", "kept-metadata-not-confirmed"):
            w.writerow(dict(time=datetime.datetime.now().isoformat(timespec="seconds"), rel=r["rel"],
                            result=result, freed_bytes=size if result == "deleted" else 0))
    print(datetime.datetime.now().isoformat(timespec="seconds"), counts,
          f"freed {freed/1e9:.3f} GB", "(dry run)" if a.dry_run else "")


if __name__ == "__main__":
    main()
