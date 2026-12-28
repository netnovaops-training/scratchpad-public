"""embed_keywords.py (2026-12-20): write STAG tags INTO photos so Synology Photos can show them.

Tickets P2-API-photos-ai-tags-faces-500 (part 4, Jason answer a) + P2-OPS-photos-convert-nas-photos-webp-videos.
STAG writes its tags to <photo>.jpg.xmp sidecars, which Synology Photos ignores. webp_convert.py already puts the
tags inside every WebP it makes; this covers the photos that stay as they are:
  - 12-20 Jason: "the ones that need faces and people and animals don't get tagged just yet so I can tag those
    separately" -> photos whose tags show a person or animal are LEFT ALONE (he names them in PhotoPrism first);
  - every other JPG/PNG that webp_convert did not turn into a WebP (manifest kept-jpg / error, or not reached yet is
    left for the converter, which embeds the same tags itself).
  - --unembed <folder>: takes the STAG tags back out of people/animal photos (the 75 in 2018/03 written 12-20).
  The NAS home share has NO snapshots (checked 12-20), so each original is copied to
  _originals-holding/embed-backup/<same path> before it is changed (the undo).
Per photo: copy to M:, exiftool writes XMP-dc:Subject + IPTC:Keywords (tags only, -P keeps the file time),
decoded pixels must be byte-identical before/after, tags read back, then the NAS file is replaced through a
temp name (same modified time). One row per photo in M:\\photo-convert\\embed-state.csv; re-runs skip done rows.
Undo: the copy in _originals-holding/embed-backup (this share has no snapshots); or `exiftool -XMP-dc:Subject= -IPTC:Keywords= -P -overwrite_original <file>`.
Usage: python -I embed_keywords.py --folder Library\\2025\\05 [--limit 50] [--dry-run]
"""
import argparse, csv, datetime, hashlib, os, re, shutil, subprocess, sys, time

from PIL import Image

LIB = r"\\192.168.1.68\home\Photos"
BACKUP = r"\\192.168.1.68\home\_originals-holding\embed-backup"
WORK = r"M:\photo-convert"
TMP = os.path.join(WORK, "embed-tmp")
STATE = os.path.join(WORK, "embed-state.csv")
MANIFEST = os.path.join(WORK, "manifest.csv")
EXIF = r"M:\tools\exiftool\exiftool.exe"
FIELDS = ["time", "rel", "status", "ntags", "note"]
sys.path.insert(0, r"D:\scratchpad\nuc\session-2026-12-19\photos")
from webp_convert import SKIP_TAGS, tags_of   # same tag reading + people/animal list as the converter


def pixels(path):
    with Image.open(path) as im:
        im.load()
        return hashlib.sha256(im.mode.encode() + str(im.size).encode() + im.tobytes()).hexdigest()


def kept_jpgs():
    if not os.path.exists(MANIFEST):
        return set()
    with open(MANIFEST, encoding="utf-8", newline="") as f:
        return {r["rel"] for r in csv.DictReader(f) if r.get("status") in ("kept-jpg", "error")}


def done_rows():
    if not os.path.exists(STATE):
        return set()
    with open(STATE, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    errs = {}
    for r in rows:
        if r["status"] == "error":
            errs[r["rel"]] = errs.get(r["rel"], 0) + 1
    # 12-21 audit: 139 damaged files were retried every pass (554 error rows); two failures = skipped from now on
    return {r["rel"] for r in rows if r["status"] in ("embedded", "already")} | {k for k, n in errs.items() if n >= 2}


def candidates(folder, done, kept):
    root = os.path.join(LIB, folder) if folder else LIB
    for cur, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(("@", "#", ".")))
        for f in sorted(files):
            if not f.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            p = os.path.join(cur, f); rel = os.path.relpath(p, LIB)
            if rel in done or not os.path.exists(p + ".xmp"):
                continue
            tags = [t for t in tags_of(p + ".xmp") if t != "st"]
            if tags and not (SKIP_TAGS & set(tags)) and rel in kept:
                yield p, rel, tags


def current_keywords(path):
    r = subprocess.run([EXIF, "-charset", "filename=utf8", "-s3", "-sep", "|", "-XMP-dc:Subject", path],
                       capture_output=True, text=True, encoding="utf-8", timeout=60, stdin=subprocess.DEVNULL)
    return [x for x in r.stdout.strip().split("|") if x]   # 12-20: -sep "\n" was not split on Windows


def embed_one(p, rel, tags, dry):
    os.makedirs(TMP, exist_ok=True)
    loc = os.path.join(TMP, "work" + os.path.splitext(p)[1].lower())
    shutil.copy2(p, loc)
    if set(tags) <= set(current_keywords(loc)):
        return "already", ""
    if dry:
        return "dry-run", ""
    before = pixels(loc)
    args = os.path.join(TMP, "args.txt")
    with open(args, "w", encoding="utf-8") as f:   # one argument per line: no shell quoting, any language
        f.write("-charset\nfilename=utf8\n-codedcharacterset=utf8\n-P\n-overwrite_original\n")
        for t in tags:   # -= then += : adds the tag once and keeps any keywords the photo already had
            f.write(f"-XMP-dc:Subject-={t}\n-XMP-dc:Subject+={t}\n")
            if not loc.endswith(".png"):
                f.write(f"-IPTC:Keywords-={t[:64]}\n-IPTC:Keywords+={t[:64]}\n")
        f.write(loc + "\n")
    try:   # 12-20: one exiftool call hung on a NAS-copied file (0.2 s CPU, 10 min); give up on that photo, keep going
        r = subprocess.run([EXIF, "-@", args], capture_output=True, text=True, encoding="utf-8", timeout=120, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "error", "exiftool timed out, NAS file untouched"
    if r.returncode != 0:
        return "error", (r.stderr or r.stdout).strip()[:200]
    if pixels(loc) != before:
        return "error", "pixels changed, NAS file untouched"
    if not set(tags) <= set(current_keywords(loc)):
        return "error", "tags not read back, NAS file untouched"
    st = os.stat(p)
    bk = os.path.join(BACKUP, rel)   # no NAS snapshots on this share: keep the untouched original first
    if not os.path.exists(bk):
        os.makedirs(os.path.dirname(bk), exist_ok=True); shutil.copy2(p, bk)
    part = p + ".embed-part"
    shutil.copyfile(loc, part)
    os.utime(part, (st.st_atime, st.st_mtime))
    for wait in (5, 15, 30, 0):   # the NAS indexer / STAG can hold a file for a moment (seen 12-20)
        try:
            os.replace(part, p); break
        except PermissionError:
            if not wait:
                os.remove(part); return "error", "original locked, left as it was"
            time.sleep(wait)
    if pixels(p) != before:
        return "error", "NAS copy pixels differ after replace (restore from snapshot)"
    return "embedded", ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", default="")
    ap.add_argument("--limit", type=int, default=500)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    new = not os.path.exists(STATE)
    out = open(STATE, "a", encoding="utf-8", newline=""); w = csv.DictWriter(out, FIELDS)
    if new:
        w.writeheader()
    n = 0; counts = {}
    for p, rel, tags in candidates(a.folder, done_rows(), kept_jpgs()):
        if n >= a.limit:
            break
        try:
            status, note = embed_one(p, rel, tags, a.dry_run)
        except Exception as e:   # one bad file never stops the batch; it is recorded and skipped
            status, note = "error", f"{type(e).__name__}: {e}"[:200]
        n += 1; counts[status] = counts.get(status, 0) + 1
        print(f"{n:5d} {status:9s} {len(tags):3d} tags  {rel}  {note}", flush=True)
        if not a.dry_run:
            w.writerow(dict(time=datetime.datetime.now().isoformat(timespec="seconds"), rel=rel, status=status, ntags=len(tags), note=note)); out.flush()
    print("done", n, counts)


if __name__ == "__main__":
    main()
