"""spike_metadata.py (2026-12-21, Phototag build step 1): prove the file-tag contract on COPIES before any app code.

For each file in M:\\phototag\\spike (JPEG, WebP, MP4, MOV copies; the NAS is never touched):
  1. hash the picture (decoded pixels; for video: ffmpeg stream hash of every stream + duration),
  2. write the contract with exiftool: XMP-dc:Subject (+ IPTC:Keywords on JPEG) and, for photos, an
     XMP-mwg-rs RegionInfo with one Face and one Pet region (Name, Type, Area, Description "accepted"/"auto 0.83"),
  3. read it back and hash again. PASS = tags read back exactly and the hash did not change.
Usage: M:\\tools\\stag-venv\\Scripts\\python.exe -I spike_metadata.py
"""
import hashlib
import json
import os
import subprocess

from PIL import Image

EXIF = r"M:\tools\exiftool\exiftool.exe"
SPIKE = r"M:\phototag\spike"
NAMES = ["Test Person", "Test Pet"]
VIDEO = (".mp4", ".mov")


def run(args, timeout=120):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          stdin=subprocess.DEVNULL, timeout=timeout)


def media_hash(p):
    if p.lower().endswith(VIDEO):
        h = run(["ffmpeg", "-v", "error", "-i", p, "-map", "0:v", "-map", "0:a?", "-c", "copy", "-f", "streamhash",
                 "-hash", "sha256", "-"]).stdout.strip()
        d = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).stdout.strip()
        return f"{hashlib.sha256(h.encode()).hexdigest()[:16]} dur={d}"
    with Image.open(p) as im:
        im.load()
        return hashlib.sha256(im.convert("RGB").tobytes()).hexdigest()[:16]


def write_args(p):
    a = ["-charset", "iptc=UTF8", "-codedcharacterset=utf8", "-P", "-overwrite_original"]
    for n in NAMES:
        a += [f"-XMP-dc:Subject-={n}", f"-XMP-dc:Subject+={n}"]
        if p.lower().endswith((".jpg", ".jpeg")):
            a += [f"-IPTC:Keywords-={n}", f"-IPTC:Keywords+={n}"]
    if not p.lower().endswith(VIDEO):
        with Image.open(p) as im:
            w, h = im.size
        region = ("{AppliedToDimensions={W=%d,H=%d,Unit=pixel},RegionList=["
                  "{Area={X=0.30,Y=0.40,W=0.10,H=0.12,Unit=normalized},Name=Test Person,Type=Face,Description=accepted},"
                  "{Area={X=0.70,Y=0.60,W=0.20,H=0.18,Unit=normalized},Name=Test Pet,Type=Pet,Description=auto 0.83}]}"
                  % (w, h))
        a.append(f"-XMP-mwg-rs:RegionInfo={region}")
    return a


def main():
    ok = 0
    files = sorted(f for f in os.listdir(SPIKE) if not f.endswith("_original"))
    for f in files:
        p = os.path.join(SPIKE, f)
        before = media_hash(p)
        r = run([EXIF] + write_args(p) + [p])
        rb = json.loads(run([EXIF, "-j", "-struct", "-XMP-dc:Subject", "-IPTC:Keywords", "-XMP-mwg-rs:RegionInfo", p]).stdout)[0]
        after = media_hash(p)
        subj = rb.get("Subject", [])
        subj = subj if isinstance(subj, list) else [subj]
        regions = [(x.get("Name"), x.get("Type"), x.get("Description"))
                   for x in rb.get("RegionInfo", {}).get("RegionList", [])]
        want_regions = [] if f.lower().endswith(VIDEO) else [("Test Person", "Face", "accepted"),
                                                             ("Test Pet", "Pet", "auto 0.83")]
        good = sorted(subj) == sorted(NAMES) and regions == want_regions and before == after and r.returncode == 0
        ok += good
        print(f"{'PASS' if good else 'FAIL'} {f}: subject={subj} regions={regions} hash_same={before == after}"
              + ("" if r.returncode == 0 else f" exiftool={r.stderr.strip()[:200]}"))
    print(f"{ok}/{len(files)} passed")


if __name__ == "__main__":
    main()
