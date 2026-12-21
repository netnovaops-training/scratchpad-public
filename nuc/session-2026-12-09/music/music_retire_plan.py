#!/usr/bin/env python3
"""music_retire_plan.py - step 4 proof of the music naming fix (12-13). READ-ONLY.
An original outside Library may be retired only if Library holds a copy with the SAME AUDIO. beets rewrote the tags
of its copies, so whole-file hashes differ; this compares the audio part only: audio payload size (file size minus the
tag blocks) + sha1 of the first 1 MB of payload. Formats: mp3 (ID3v2 head, ID3v1/APE tail skipped), flac (metadata
blocks skipped), m4a/mp4 (the mdat atom), others (whole file).
Run in music-sort as root:  python music_retire_plan.py  -> /config/retire-keys-library.tsv, /config/retire-plan.tsv
retire-plan.tsv: status<TAB>source<TAB>library-copy   status = proven | no-copy | unreadable"""
import hashlib, os, struct, sys

ROOT, LIB = "/music", "/music/Library"
SKIP_TOP = {"Library", "#recycle", "Traktor", "Music Vids", "@eaDir"}
EXT = {".mp3", ".flac", ".m4a", ".mp4", ".ogg", ".opus", ".wav", ".aiff", ".aif", ".wma", ".ape", ".wv"}
MB = 1 << 20


def span(path):
    size = os.path.getsize(path)
    ext = os.path.splitext(path)[1].lower()
    with open(path, "rb") as f:
        if ext == ".mp3":
            start, end = 0, size
            head = f.read(10)
            if head[:3] == b"ID3":
                s = head[6:10]
                start = 10 + ((s[0] & 0x7F) << 21 | (s[1] & 0x7F) << 14 | (s[2] & 0x7F) << 7 | (s[3] & 0x7F))
                if head[5] & 0x10:
                    start += 10
            if size >= 128:
                f.seek(size - 128)
                if f.read(3) == b"TAG":
                    end -= 128
            if end >= 32:
                f.seek(end - 32)
                t = f.read(32)
                if t[:8] == b"APETAGEX":
                    end -= struct.unpack("<I", t[12:16])[0] + (32 if struct.unpack("<I", t[20:24])[0] & 0x80000000 else 0)
            return start, end
        if ext == ".flac":
            if f.read(4) != b"fLaC":
                return 0, size
            pos = 4
            while True:
                h = f.read(4)
                if len(h) < 4:
                    return pos, size
                ln = int.from_bytes(h[1:4], "big")
                pos += 4 + ln
                f.seek(pos)
                if h[0] & 0x80:
                    return pos, size
        if ext in (".m4a", ".mp4"):
            pos = 0
            while pos + 8 <= size:
                f.seek(pos)
                h = f.read(16)
                ln, typ = struct.unpack(">I", h[:4])[0], h[4:8]
                hl = 8
                if ln == 1:
                    ln, hl = struct.unpack(">Q", h[8:16])[0], 16
                elif ln == 0:
                    ln = size - pos
                if typ == b"mdat":
                    return pos + hl, pos + ln
                if ln < 8:
                    break
                pos += ln
        return 0, size


def key(path):
    a, b = span(path)
    with open(path, "rb") as f:
        f.seek(a)
        return f"{b - a}:{hashlib.sha1(f.read(min(MB, b - a))).hexdigest()}"


def files(base, skip=()):
    for d, dirs, fs in os.walk(base):
        dirs[:] = [x for x in dirs if x not in skip and not x.startswith(".")]
        for f in fs:
            if os.path.splitext(f)[1].lower() in EXT:
                yield os.path.join(d, f)


lib = {}
with open("/config/retire-keys-library.tsv", "w", encoding="utf-8", errors="surrogateescape") as fh:
    for p in files(LIB):
        try:
            k = key(p)
        except Exception:
            continue
        lib.setdefault(k, p)
        fh.write(f"{k}\t{p}\n")
print("library files keyed", len(lib), flush=True)
only = sys.argv[1:]   # optional: limit to these top folders
counts = {"proven": 0, "no-copy": 0, "unreadable": 0}
with open("/config/retire-plan.tsv", "w", encoding="utf-8", errors="surrogateescape") as out:
    for top in sorted(os.listdir(ROOT)):
        if top in SKIP_TOP or top.startswith(".") or (only and top not in only):
            continue
        base = os.path.join(ROOT, top)
        for p in ([base] if os.path.isfile(base) else files(base, SKIP_TOP)):
            if os.path.splitext(p)[1].lower() not in EXT:
                continue
            try:
                k = key(p)
                st, cp = ("proven", lib[k]) if k in lib else ("no-copy", "")
            except Exception:
                st, cp = "unreadable", ""
            counts[st] += 1
            out.write(f"{st}\t{p}\t{cp}\n")
print(counts)
