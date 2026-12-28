"""metadata_reconcile.py (2026-12-21): before any held original is purged, make sure its converted copy carries every
meaningful piece of metadata the original had.

Jason 12-21: "Grab the gps data to copy and other metadata then when everything from the original is complete through
a script turn on a purge". Pairs: M:\\photo-convert\\manifest.csv "converted" (JPG -> WebP) and video-manifest.csv
"converted" (-> H.264 MP4); originals in \\\\NAS\\home\\_originals-holding\\Photos\\<rel>.
Checked tags (any group; values compared as text, GPS to 1e-4 deg): see TAGS. Orientation is NOT copied (rotation is
baked into the converted pixels). Per pair:
  complete   every TAG present in the original is present and equal in the converted copy
  fixed      something was missing/different; copied from the original (exiftool -tagsFromFile, -P), re-read = equal
  error      could not fix (note says why); the original must NOT be purged
  missing    original or converted file not found
Fix writes a local copy on M:, checks the picture/video stream is unchanged (Pillow pixels / ffmpeg stream md5),
then replaces the NAS file through a temp name with the same modified time.
Rows: M:\\photo-convert\\metadata-reconcile.csv; holding_purge.py deletes only originals whose last row is complete/fixed.
Usage: python -I metadata_reconcile.py [--kind photos|videos|all] [--limit N] [--check-only]
"""
import argparse, csv, datetime, hashlib, json, os, shutil, subprocess

LIB = r"\\192.168.1.68\home\Photos"
HOLD = r"\\192.168.1.68\home\_originals-holding\Photos"
WORK = r"M:\photo-convert"
OUT = os.path.join(WORK, "metadata-reconcile.csv")
EXIF = r"M:\tools\exiftool\exiftool.exe"
FIELDS = ["time", "kind", "rel", "status", "fixed_tags", "note"]
TAGS = ["DateTimeOriginal", "CreateDate", "OffsetTimeOriginal", "GPSLatitude", "GPSLongitude", "GPSAltitude",
        "Make", "Model", "LensModel", "Artist", "Copyright", "ImageDescription", "Description", "Title",
        "Subject", "Keywords", "Rating", "RegionInfo"]
BATCH = 100


def read(paths):
    """exiftool -j for many files at once -> {normcase path: {tag: value}} (numeric GPS)."""
    if not paths:
        return {}
    args = os.path.join(WORK, "tmp", f"mr-args-{os.getpid()}.txt")
    os.makedirs(os.path.dirname(args), exist_ok=True)
    with open(args, "w", encoding="utf-8") as f:
        f.write("-charset\nfilename=utf8\n-j\n-n\n-api\nLargeFileSupport=1\n-struct\n")
        f.write("".join(f"-{t}\n" for t in TAGS) + "".join(p + "\n" for p in paths))
    r = subprocess.run([EXIF, "-@", args], capture_output=True, text=True, encoding="utf-8", timeout=1800,
                       stdin=subprocess.DEVNULL)
    try:
        rows = json.loads(r.stdout or "[]")
    except ValueError:
        rows = []
    return {os.path.normcase(os.path.normpath(d["SourceFile"])): {k: v for k, v in d.items() if k in TAGS}
            for d in rows}


def same(tag, a, b):
    if b is None:
        return False
    if tag.startswith("GPS"):
        try:
            return abs(float(a) - float(b)) < (1.0 if tag == "GPSAltitude" else 1e-4)
        except (TypeError, ValueError):
            return str(a) == str(b)
    if isinstance(a, list) or isinstance(b, list):
        la = a if isinstance(a, list) else [a]; lb = b if isinstance(b, list) else [b]
        return {str(x) for x in la} <= {str(x) for x in lb}
    if "Date" in tag:   # 12-21: same moment written with/without "+02:00" or sub-seconds counts as equal
        return str(a)[:19] == str(b)[:19]
    if tag == "RegionInfo":
        return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    return str(a).strip() == str(b).strip()


def blank(t, v):
    """12-21 test: originals carry Description = spaces, Rating = 0, zero dates: nothing to keep."""
    if v in (None, [], "") or (isinstance(v, str) and (not v.strip() or v.startswith("0000:00:00"))):
        return True
    return t == "Rating" and str(v) == "0"


def gaps(o, c):
    # 12-21 full run: WebP has no IPTC, so IPTC Keywords live on as XMP dc:Subject there (same words)
    c = dict(c)
    if "Keywords" not in c and "Subject" in c:
        c["Keywords"] = c["Subject"]
    return [t for t, v in o.items() if not blank(t, v) and not same(t, v, c.get(t))]


def content_hash(path, kind):
    if kind == "videos":
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0", "-c", "copy", "-f", "md5", "-"],
                           capture_output=True, text=True, timeout=900)
        return r.stdout.strip()
    from PIL import Image
    with Image.open(path) as im:
        im.load()
        return hashlib.sha256(im.mode.encode() + str(im.size).encode() + im.tobytes()).hexdigest()


def fix(orig, conv, kind, tags):
    loc = os.path.join(WORK, "tmp", f"mr-work-{os.getpid()}" + os.path.splitext(conv)[1].lower())
    shutil.copy2(conv, loc)
    before = content_hash(loc, kind)
    cmd = [EXIF, "-charset", "filename=utf8", "-api", "LargeFileSupport=1", "-P", "-overwrite_original",
           "-tagsFromFile", orig]
    for t in tags:
        if t in ("GPSLatitude", "GPSLongitude", "GPSAltitude"):
            cmd += ["-GPS:all", "-XMP-exif:GPS*", "-Keys:GPSCoordinates", "-ItemList:GPSCoordinates"] \
                if kind == "videos" else ["-GPS:all"]
        elif kind == "photos" and t == "Keywords":   # WebP: no IPTC block; keep the words as XMP dc:Subject
            cmd.append("-XMP-dc:Subject<Keywords")
        elif kind == "photos" and t == "CreateDate":   # 12-21: EXIF CreateDate did not stick in WebP; XMP does
            cmd += ["-CreateDate", "-XMP-xmp:CreateDate<CreateDate"]
        else:
            cmd.append(f"-{t}")
    cmd.append(loc)
    r = subprocess.run(list(dict.fromkeys(cmd)), capture_output=True, text=True, encoding="utf-8", timeout=600,
                       stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        return "error", (r.stderr or r.stdout).strip()[:200]
    still = gaps(read([orig]).get(os.path.normcase(os.path.normpath(orig)), {}),
                 read([loc]).get(os.path.normcase(os.path.normpath(loc)), {}))
    if still:
        return "error", "still missing after copy: " + " ".join(still)
    if content_hash(loc, kind) != before:
        return "error", "picture/stream changed, NAS file untouched"
    st = os.stat(conv)
    part = conv + ".meta-part"
    shutil.copyfile(loc, part)
    os.utime(part, (st.st_atime, st.st_mtime))
    os.replace(part, conv)
    os.remove(loc)
    return "fixed", ""


def pairs(kind):
    src = {"photos": ("manifest.csv", ".webp"), "videos": ("video-manifest.csv", ".mp4")}[kind]
    with open(os.path.join(WORK, src[0]), encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["status"] == "converted":
                rel = r["rel"]
                yield rel, os.path.join(HOLD, rel), os.path.splitext(os.path.join(LIB, rel))[0] + src[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", default="all", choices=["photos", "videos", "all"])
    ap.add_argument("--limit", type=int, default=10 ** 7)
    ap.add_argument("--check-only", action="store_true")
    a = ap.parse_args()
    done = set()
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8", newline="") as f:
            done = {(r["kind"], r["rel"]) for r in csv.DictReader(f) if r["status"] in ("complete", "fixed")}
    new = not os.path.exists(OUT)
    out = open(OUT, "a", encoding="utf-8", newline=""); w = csv.DictWriter(out, FIELDS)
    if new:
        w.writeheader()
    counts, n = {}, 0
    for kind in (["photos", "videos"] if a.kind == "all" else [a.kind]):
        todo = [p for p in pairs(kind) if (kind, p[0]) not in done][:max(0, a.limit - n)]
        for i in range(0, len(todo), BATCH):
            chunk = todo[i:i + BATCH]
            have = [(rel, o, c) for rel, o, c in chunk if os.path.exists(o) and os.path.exists(c)]
            meta_o = read([o for _, o, _ in have]); meta_c = read([c for _, _, c in have])
            for rel, o, c in chunk:
                note, fixed = "", ""
                if not (os.path.exists(o) and os.path.exists(c)):
                    status, note = "missing", "original" if not os.path.exists(o) else "converted"
                else:
                    g = gaps(meta_o.get(os.path.normcase(os.path.normpath(o)), {}),
                             meta_c.get(os.path.normcase(os.path.normpath(c)), {}))
                    if not g:
                        status = "complete"
                    elif a.check_only:
                        status, fixed = "gaps", " ".join(g)
                    else:
                        fixed = " ".join(g)
                        try:
                            status, note = fix(o, c, kind, g)
                        except Exception as e:   # one bad file never stops the run; it is never purged
                            status, note = "error", f"{type(e).__name__}: {e}"[:200]
                counts[status] = counts.get(status, 0) + 1
                w.writerow(dict(time=datetime.datetime.now().isoformat(timespec="seconds"), kind=kind, rel=rel,
                                status=status, fixed_tags=fixed, note=note))
            out.flush(); n += len(chunk)
            print(kind, n, counts, flush=True)
    print("done", counts, flush=True)


if __name__ == "__main__":
    main()
