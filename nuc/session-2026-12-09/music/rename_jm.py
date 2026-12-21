#!/usr/bin/env python3
"""rename_jm.py - give NAS Music/Jason's Music clean "Artist - Title.ext" names (2026-12-09).

Jason 12-09: "We'll need to fix the file names too"; picked "Artist - Title". The dry run found no byte-identical
"(1)" copies (36 same-size twins differ by sha256), but 490 names wanted by 2+ files; Jason: "Keep best, delete rest"
for the ones of the same length.
Runs inside the music-sort image (mutagen) with the NAS Music share at /music, the music-sort folder at /w:
    docker run --rm -i --user 0 -v nas_music_relay:/music -v ~/music-sort:/w --entrypoint python \
        music-sort:2026-12-08 - plan|apply < rename_jm.py
Rules, per audio file (any depth; folders kept as they are):
  * name = "<artist> - <title><ext>" from the file's own tags (artist, else albumartist). No tags -> the old name
    with the track prefix ("1-11 ", "04. ", "24 - ") and a trailing " (N)" removed, spaces collapsed.
  * Characters a NAS/Windows name cannot hold (/ \\ : * ? " < > |) become "-" or are dropped; 180-char cap.
  * Files in one folder that want the same name (case-insensitive) AND are within 3 s of each other's length =
    the same song: the best stays (lossless, then bitrate, then size), the rest are MOVED to the hold
    /music/to-delete-jm/<rel> (deleted only after the keeper check). Different lengths = other versions: kept,
    named " (2)", " (3)" ... Never overwrite.
plan  writes /w/rename-jm-plan.tsv (action, old, new-or-keeper) and prints counts + examples; changes nothing.
apply re-checks each row and appends what it did to /w/rename-jm-undo.tsv ("renamed<TAB>new<TAB>old",
      "held<TAB>holdpath<TAB>old<TAB>keeper-old-path").  Undo a rename: mv new old.
"""
import os
import re
import shutil
import sys

import mutagen

ROOT, HOLD = "/music/Jason's Music", "/music/to-delete-jm"
AUD = (".mp3", ".flac", ".m4a", ".wav", ".ogg", ".aac")
PREFIX = re.compile(r"^\s*\d{1,3}(?:-\d{1,3})?\s*(?:[.)_-]\s*|\s+)(?=\S)")
COPYN = re.compile(r"\s*\(\d\)$")
BAD = {"/": "-", "\\": "-", ":": " -", "*": "", "?": "", '"': "'", "<": "", ">": "", "|": "-"}
TOL = 3.0


def clean(s: str) -> str:
    for a, b in BAD.items():
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip(" .")


def tag(m, *keys) -> str:
    for k in keys:
        v = m.get(k) if m else None
        if v and str(v[0]).strip():
            return str(v[0]).strip()
    return ""


def look(path: str):
    """(wanted name, length s, quality key) for one file."""
    stem, ext = os.path.splitext(os.path.basename(path))
    try:
        e, m = mutagen.File(path, easy=True), mutagen.File(path)
    except Exception:
        e = m = None
    artist, title = tag(e, "artist", "albumartist"), tag(e, "title")
    if artist and title:
        new = f"{clean(artist)} - {clean(title)}"
    else:
        new = clean(COPYN.sub("", PREFIX.sub("", stem))) or clean(stem)
    length = float(getattr(getattr(m, "info", None), "length", 0) or 0)
    lossless = type(m).__name__ in ("FLAC", "WAVE") if m else False
    br = int(getattr(getattr(m, "info", None), "bitrate", 0) or 0)
    return new[:180] + ext, length, (not lossless, -br, -os.path.getsize(path), path)


def plan():
    rows = []
    for d, _, fs in os.walk(ROOT):
        fs = sorted(f for f in fs if f.lower().endswith(AUD))
        if not fs:
            continue
        info = {f: look(os.path.join(d, f)) for f in fs}
        groups = {}
        for f in fs:
            groups.setdefault(info[f][0].lower(), []).append(f)
        final, taken = {}, set()
        for key, g in groups.items():
            g = sorted(g, key=lambda f: info[f][2])
            versions = []
            while g:
                best, rest = g[0], g[1:]
                same = [f for f in rest if abs(info[f][1] - info[best][1]) <= TOL]
                rows += [("hold", os.path.join(d, f), os.path.join(d, best)) for f in same]
                versions.append(best)
                g = [f for f in rest if f not in same]
            base, ext = os.path.splitext(info[versions[0]][0])
            for n, f in enumerate(versions, 1):
                final[f] = info[f][0] if n == 1 else f"{base} ({n}){ext}"
        for f, new in final.items():
            if new != f:
                rows.append(("rename", os.path.join(d, f), os.path.join(d, new)))
    with open("/w/rename-jm-plan.tsv", "w", encoding="utf-8", errors="surrogateescape") as o:
        for r in rows:
            o.write("\t".join(r) + "\n")
    ren = [r for r in rows if r[0] == "rename"]
    held = [r for r in rows if r[0] == "hold"]
    print("renames", len(ren), "held (same song, worse copy)", len(held),
          "MB held", round(sum(os.path.getsize(r[1]) for r in held) / 1e6),
          "other versions with (N)", sum(bool(re.search(r" \(\d+\)\.\w+$", r[2])) for r in ren))
    for r in held[:: max(1, len(held) // 6)][:6]:
        print("  hold:", os.path.basename(r[1]), "| keep:", os.path.basename(r[2]))


def apply():
    done = {"renamed": 0, "held": 0, "skip": 0}
    rows = [l.rstrip("\n").split("\t") for l in open("/w/rename-jm-plan.tsv", encoding="utf-8",
                                                       errors="surrogateescape")]
    with open("/w/rename-jm-undo.tsv", "a", encoding="utf-8", errors="surrogateescape") as u:
        for act, a, b in [r for r in rows if r[0] == "hold"]:
            dst = os.path.join(HOLD, os.path.relpath(a, ROOT))
            if os.path.exists(a) and os.path.exists(b):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.move(a, dst)
                u.write(f"held\t{dst}\t{a}\t{b}\n")
                done["held"] += 1
            else:
                done["skip"] += 1
        for act, a, b in [r for r in rows if r[0] == "rename"]:
            if os.path.exists(a) and (not os.path.exists(b) or os.path.samefile(a, b)):
                os.rename(a, b)
                u.write(f"renamed\t{b}\t{a}\n")
                done["renamed"] += 1
            else:
                done["skip"] += 1
    print(done)


if __name__ == "__main__":
    {"plan": plan, "apply": apply}[sys.argv[1]]()
