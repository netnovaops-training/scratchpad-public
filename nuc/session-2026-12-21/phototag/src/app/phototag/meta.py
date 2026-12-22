"""meta.py: the file-tag contract (read and write), the only code that touches tags inside photo/video files.

Contract (proved on copies 2026-12-21 by spike_metadata.py, JPEG/WebP/MP4/MOV, pixels unchanged):
  photos  XMP-dc:Subject (+ IPTC:Keywords on JPEG) = names; XMP-mwg-rs:RegionInfo = one region per named face/pet:
          Type Face|Pet, Name, Area (normalized centre x/y + w/h, as displayed), Description "accepted" | "auto 0.83"
  videos  XMP-dc:Subject only (exiftool -m: phone MP4s carry harmless trailing bytes).
Regions whose Description does not start with "accepted"/"auto " belong to another tool and are kept as they are.
Keywords Phototag does not own (STAG tags, Jason's own) are kept as they are.
"""
import hashlib
import json
import subprocess

from PIL import Image, ImageOps

from common import EXIFTOOL, OWN_PREFIXES, VIDEO_EXT


def _run(args, timeout=60):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          stdin=subprocess.DEVNULL, timeout=timeout)


def is_video(path):
    return path.lower().endswith(VIDEO_EXT)


def read_many(paths, timeout=300):
    """{path: {"subject": [...], "regions": [{name,type,description,x,y,w,h}]}} for many files in one exiftool call."""
    if not paths:
        return {}
    r = _run([EXIFTOOL, "-j", "-struct", "-m", "-q", "-XMP-dc:Subject", "-IPTC:Keywords",
              "-XMP-mwg-rs:RegionInfo"] + list(paths), timeout=timeout)
    out = {}
    for rec in json.loads(r.stdout or "[]"):
        subj = rec.get("Subject", [])
        subj = [str(s) for s in (subj if isinstance(subj, list) else [subj])]
        regions = []
        for reg in (rec.get("RegionInfo") or {}).get("RegionList", []) or []:
            a = reg.get("Area") or {}
            try:
                w, h = float(a.get("W", 0)), float(a.get("H", 0))
                regions.append({"name": reg.get("Name"), "type": reg.get("Type"),
                                "description": str(reg.get("Description") or ""),
                                "x": float(a.get("X", 0)) - w / 2, "y": float(a.get("Y", 0)) - h / 2, "w": w, "h": h})
            except (TypeError, ValueError):
                continue
        out[rec["SourceFile"]] = {"subject": subj, "regions": regions}
    return out


def owned(region):
    return region.get("description", "").startswith(OWN_PREFIXES)


def media_hash(path):
    """Hash of what you SEE: decoded pixels for photos, stream packets + duration for videos."""
    if is_video(path):
        s = _run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:v", "-map", "0:a?", "-c", "copy", "-f",
                  "streamhash", "-hash", "sha256", "-"], timeout=600).stdout.strip()
        d = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).stdout.strip()
        if not s:
            raise RuntimeError("could not read video streams")
        return hashlib.sha256((s + d).encode()).hexdigest()
    with Image.open(path) as im:
        im.load()
        return hashlib.sha256(im.convert("RGB").tobytes()).hexdigest()


def oriented_size(path):
    with Image.open(path) as im:
        return ImageOps.exif_transpose(im).size


def _region_struct(r):
    def num(v):
        return f"{min(max(v, 0.0), 1.0):.5f}"
    desc = r["description"].replace(",", " ").replace("}", "").replace("|", "")
    name = str(r["name"] or "").replace("|", "")
    return ("{Area={X=%s,Y=%s,W=%s,H=%s,Unit=normalized},Name=%s,Type=%s,Description=%s}"
            % (num(r["x"] + r["w"] / 2), num(r["y"] + r["h"] / 2), num(r["w"]), num(r["h"]),
               name.replace(",", "|,").replace("}", "|}").replace("{", "|{").replace("=", "|=").replace("]", "|]"),
               r["type"], desc))


def write_args(path, subjects, regions, size):
    """exiftool arguments that make the file's tags equal the desired state (replace, never append)."""
    a = ["-charset", "iptc=UTF8", "-codedcharacterset=utf8", "-P", "-overwrite_original", "-m", "-sep", "\x1f"]
    a.append("-XMP-dc:Subject=" + "\x1f".join(subjects) if subjects else "-XMP-dc:Subject=")
    if path.lower().endswith((".jpg", ".jpeg")):
        a.append("-IPTC:Keywords=" + "\x1f".join(subjects) if subjects else "-IPTC:Keywords=")
    if not is_video(path):
        if regions:
            w, h = size
            a.append("-XMP-mwg-rs:RegionInfo={AppliedToDimensions={W=%d,H=%d,Unit=pixel},RegionList=[%s]}"
                     % (w, h, ",".join(_region_struct(r) for r in regions)))
        else:
            a.append("-XMP-mwg-rs:RegionInfo=")
    return a


def write(path, subjects, regions, timeout=None):
    """Write tags in place on a LOCAL copy. Raises on any exiftool error."""
    size = None if is_video(path) else oriented_size(path)
    r = _run([EXIFTOOL] + write_args(path, subjects, regions, size) + [path],
             timeout=timeout or (900 if is_video(path) else 60))
    if r.returncode != 0:
        raise RuntimeError(("exiftool: " + (r.stderr or r.stdout)).strip()[:300])


def matches(got, subjects, regions, video):
    """True when the read-back equals the desired state (order-free; areas within 0.001)."""
    if sorted(got["subject"]) != sorted(subjects):
        return False
    if video:
        return True
    # 12-22: was round(x, 2) equality; 23 writes were parked when a value sat on a rounding edge (0.125 vs 0.12499).
    # Now: same names/types/descriptions, and each area within 0.002 of its partner.
    key = lambda r: (str(r["name"]), str(r["type"]), str(r["description"]), r["x"], r["y"], r["w"], r["h"])
    a, b = sorted(map(key, got["regions"])), sorted(map(key, regions))
    return len(a) == len(b) and all(x[:3] == y[:3] and all(abs(u - v) < 0.002 for u, v in zip(x[3:], y[3:]))
                                    for x, y in zip(a, b))
