#!/usr/bin/env python3
"""raw_rule_plan.py - photo library ticket (P1-BAK-photo-library-everything-p-nas-pictures): RAW rule DRY RUN.

Run (NAS, as jay):  python3 ~/t1014/raw_rule_plan.py [DIR ...]      default DIRs: PhotoLibrary Nikon
Reads only. Changes nothing. Writes ~/t1014/raw-rule-plan.tsv and prints totals.

Jason's rule (2026-11-19): "remove Raw and NEF if I have a copy of the same file and name as a jpg";
a RAW with no JPG is converted to JPG, then the RAW goes. "Remove" = the hold folder, never a delete.

Each RAW (.nef .dng .nrw .cr2 .arw) under the given folders of /volume1/homes/jay/Photos gets one action:
  hold-samedir   a JPG/HEIC with the same name stem sits in the same folder (camera RAW+JPG pair)
  hold-samedate  a same-stem JPG elsewhere in Photos has the SAME capture time (DateTimeOriginal) as the RAW
  check          same-stem JPG elsewhere, but capture time differs or is unknown (DSC_0001 repeats across
                 cameras/years, so a name alone is not proof); left for a person to look at
  convert        no same-stem JPG anywhere in Photos: convert to JPG first (raw_to_jpg.py), then hold
.hif (Nikon HEIF) is a finished picture, not RAW: counted, never touched.
Capture times come from a small pure-Python TIFF/EXIF reader (the NAS has no Pillow/rawpy); NEF and DNG are
TIFF files, JPG carries the same TIFF block inside APP1.
OUTCOME: written 2026-12-01 (autopilot) for the RAW-rule step; result is recorded on the ticket History.
"""
import os
import struct
import sys
from collections import Counter, defaultdict

ROOT = "/volume1/homes/jay/Photos"
OUT = os.path.expanduser("~/t1014/raw-rule-plan.tsv")
RAW = {".nef", ".dng", ".nrw", ".cr2", ".arw"}
PIC = {".jpg", ".jpeg", ".heic"}
SKIP_DIRS = {"@eaDir", "#recycle", "#snapshot"}


def walk(top):
    """Yield file paths under top, skipping Synology index/recycle folders."""
    for d, subs, files in os.walk(top):
        subs[:] = [s for s in subs if s not in SKIP_DIRS]
        for f in files:
            yield os.path.join(d, f)


def tiff_dto(buf, base=0):
    """DateTimeOriginal (or IFD0 DateTime) from a TIFF block starting at buf[base]; None if absent/bad."""
    try:
        end = "<" if buf[base:base + 2] == b"II" else ">" if buf[base:base + 2] == b"MM" else None
        if not end:
            return None
        u16 = lambda o: struct.unpack_from(end + "H", buf, base + o)[0]
        u32 = lambda o: struct.unpack_from(end + "I", buf, base + o)[0]

        def entries(off):
            n = u16(off)
            for i in range(n):
                e = off + 2 + 12 * i
                yield u16(e), u16(e + 2), u32(e + 4), e + 8

        def ascii_at(cnt, valoff):
            o = u32(valoff) if cnt > 4 else valoff
            return buf[base + o:base + o + cnt].split(b"\0")[0].decode("ascii", "replace").strip()

        ifd0 = u32(4)
        dt, exif = None, None
        for tag, typ, cnt, vo in entries(ifd0):
            if tag == 0x0132 and typ == 2:
                dt = ascii_at(cnt, vo)
            elif tag == 0x8769:
                exif = u32(vo)
        if exif:
            for tag, typ, cnt, vo in entries(exif):
                if tag == 0x9003 and typ == 2:
                    return ascii_at(cnt, vo) or dt
        return dt or None
    except (struct.error, IndexError, UnicodeError):
        return None


def capture_time(path):
    """Capture time string 'YYYY:MM:DD HH:MM:SS' for a RAW (TIFF) or JPG (APP1 Exif); None when unknown."""
    try:
        with open(path, "rb") as f:
            head = f.read(1 << 20)
    except OSError:
        return None
    if head[:2] in (b"II", b"MM"):
        return tiff_dto(head)
    i = head.find(b"Exif\0\0")
    return tiff_dto(head, i + 6) if i >= 0 else None


def main(dirs):
    """Index same-stem pictures across Photos, classify every RAW under dirs, write the plan TSV."""
    pics = defaultdict(list)
    for p in walk(ROOT):
        stem, ext = os.path.splitext(os.path.basename(p))
        if ext.lower() in PIC:
            pics[stem.lower()].append(p)
    rows, hif, counts, sizes = [], 0, Counter(), Counter()
    for d in dirs:
        for p in walk(os.path.join(ROOT, d)):
            stem, ext = os.path.splitext(os.path.basename(p))
            ext = ext.lower()
            if ext == ".hif":
                hif += 1
                continue
            if ext not in RAW:
                continue
            cands = pics.get(stem.lower(), [])
            same = [c for c in cands if os.path.dirname(c) == os.path.dirname(p)]
            if same:
                act, match = "hold-samedir", same[0]
            elif cands:
                rt = capture_time(p)
                hit = [c for c in cands if rt and capture_time(c) == rt]
                act, match = ("hold-samedate", hit[0]) if hit else ("check", cands[0])
            else:
                act, match = "convert", ""
            size = os.path.getsize(p)
            counts[act] += 1
            sizes[act] += size
            rows.append((act, p, match, str(size)))
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("action\traw\tjpg_match\tsize\n")
        for r in rows:
            f.write("\t".join(r) + "\n")
    for a in ("hold-samedir", "hold-samedate", "check", "convert"):
        print(f"{a}\t{counts[a]}\t{sizes[a] / 1e9:.1f} GB")
    print(f"hif (not RAW, untouched)\t{hif}")
    print(f"plan -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["PhotoLibrary", "Nikon"]))
