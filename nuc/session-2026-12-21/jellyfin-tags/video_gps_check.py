"""video_gps_check.py (2026-12-21): did H.264 conversion keep each video's GPS? Fix from the held original if not.

Ticket P2-API-jellyfin-music-photos-libraries-free-local part 2. Jason 12-21: "keep the gps data in all photos and
videos"; "We should still have the originals so grab the data there".
video_h264.py copies metadata (-map_metadata 0) but never checked GPS. For every "converted" row of
M:\\photo-convert\\video-manifest.csv: read GPS (exiftool Composite:GPSLatitude/Longitude, any group) from the held
original (\\\\NAS\\home\\_originals-holding\\Photos\\<rel>) and from the converted .mp4 in the library.
  ok        both have GPS within 0.0001 deg, or the original has none
  lost      original has GPS, converted has none           -> --fix copies it
  differs   both have GPS but far apart (reported, never touched)
  missing   original or converted file not found
--fix, per lost file: copy mp4 to M:, exiftool -tagsFromFile <original> GPS tags (Keys, ItemList, UserData), -P;
read GPS back; video stream bytes unchanged (ffmpeg -c copy md5 of stream 0 before/after); then replace the NAS file
through a temp name with the same modified time. Rows go to M:\\photo-convert\\video-gps.csv (re-runs skip ok/fixed).
Usage: python -I video_gps_check.py [--limit N] [--fix]
"""
import argparse, csv, datetime, json, os, shutil, subprocess

LIB = r"\\192.168.1.68\home\Photos"
HOLD = r"\\192.168.1.68\home\_originals-holding\Photos"
WORK = r"M:\photo-convert"
MANIFEST = os.path.join(WORK, "video-manifest.csv")
OUT = os.path.join(WORK, "video-gps.csv")
EXIF = r"M:\tools\exiftool\exiftool.exe"
FIELDS = ["time", "rel", "status", "orig_gps", "new_gps", "note"]


def gps(path):
    r = subprocess.run([EXIF, "-charset", "filename=utf8", "-j", "-n", "-api", "LargeFileSupport=1",
                        "-Composite:GPSLatitude", "-Composite:GPSLongitude", path],
                       capture_output=True, text=True, encoding="utf-8", timeout=180, stdin=subprocess.DEVNULL)
    try:
        d = json.loads(r.stdout)[0]
    except (ValueError, IndexError):
        return None
    if "GPSLatitude" in d and "GPSLongitude" in d:
        return (float(d["GPSLatitude"]), float(d["GPSLongitude"]))
    return None


def stream_md5(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0", "-c", "copy", "-f", "md5", "-"],
                       capture_output=True, text=True, timeout=600)
    return r.stdout.strip()


def fix(orig, new):
    loc = os.path.join(WORK, "tmp", "gpsfix.mp4")
    os.makedirs(os.path.dirname(loc), exist_ok=True)
    shutil.copy2(new, loc)
    before = stream_md5(loc)
    r = subprocess.run([EXIF, "-charset", "filename=utf8", "-api", "LargeFileSupport=1", "-P", "-overwrite_original",
                        "-tagsFromFile", orig, "-Keys:GPSCoordinates<Composite:GPSPosition",
                        "-ItemList:GPSCoordinates<Composite:GPSPosition", "-UserData:GPSCoordinates<Composite:GPSPosition",
                        loc], capture_output=True, text=True, encoding="utf-8", timeout=300, stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        return "error", (r.stderr or r.stdout).strip()[:200]
    if not gps(loc):
        return "error", "GPS not read back, NAS file untouched"
    if stream_md5(loc) != before:
        return "error", "video stream changed, NAS file untouched"
    st = os.stat(new)
    part = new + ".gps-part"
    shutil.copyfile(loc, part)
    os.utime(part, (st.st_atime, st.st_mtime))
    os.replace(part, new)
    os.remove(loc)
    return "fixed", ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=100000)
    ap.add_argument("--fix", action="store_true")
    a = ap.parse_args()
    done = set()
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8", newline="") as f:
            done = {r["rel"] for r in csv.DictReader(f) if r["status"] in ("ok", "fixed")}
    with open(MANIFEST, encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["status"] == "converted" and r["rel"] not in done]
    new_file = not os.path.exists(OUT)
    out = open(OUT, "a", encoding="utf-8", newline=""); w = csv.DictWriter(out, FIELDS)
    if new_file:
        w.writeheader()
    counts = {}
    for n, r in enumerate(rows[:a.limit], 1):
        rel = r["rel"]
        orig = os.path.join(HOLD, rel)
        new = os.path.splitext(os.path.join(LIB, rel))[0] + ".mp4"
        note = ""
        if not (os.path.exists(orig) and os.path.exists(new)):
            status, og, ng = "missing", None, None
            note = "original" if not os.path.exists(orig) else "converted"
        else:
            og, ng = gps(orig), gps(new)
            if not og:
                status = "ok"
            elif not ng:
                status = "lost"
                if a.fix:
                    try:
                        status, note = fix(orig, new)
                    except Exception as e:   # one bad file never stops the run
                        status, note = "error", f"{type(e).__name__}: {e}"[:200]
            elif abs(og[0] - ng[0]) > 1e-4 or abs(og[1] - ng[1]) > 1e-4:
                status = "differs"
            else:
                status = "ok"
        counts[status] = counts.get(status, 0) + 1
        w.writerow(dict(time=datetime.datetime.now().isoformat(timespec="seconds"), rel=rel, status=status,
                        orig_gps=bool(og), new_gps=bool(ng), note=note)); out.flush()
        if n % 100 == 0:
            print(n, counts, flush=True)
    print("done", counts, flush=True)


if __name__ == "__main__":
    main()
