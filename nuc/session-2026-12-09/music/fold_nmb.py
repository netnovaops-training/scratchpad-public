#!/usr/bin/env python3
"""fold_nmb.py - fold the songs found only in home/jay/New Music Backup into Music/Jason's Music (2026-12-09).

Jason 12-09: "1 yes" = move the songs that exist only in the backup into Jason's Music, then retire the backup.
Input: /music/_incoming-nmb/ (607 copies staged on the NAS by cp -p; the backup itself is untouched).
Runs inside the music-sort image (mutagen), like rename_jm.py:
    docker run --rm -i --user 0 -v nas_music_relay:/music -v ~/music-sort:/w --entrypoint python \
        music-sort:2026-12-08 - plan|apply < fold_nmb.py
A staged song is ALREADY KEPT when its "artist - title" (from tags, mix name included) matches a Library item
(library.db, same length within 3 s) or a Jason's Music file of that name (same length within 3 s). A name match
with a different length is another version and is folded in. Kept-already copies stay in _incoming-nmb (copies of
the backup; deleted with the staging folder afterwards).
Folded songs get the rename_jm.py name "Artist - Title.ext" (no tags: file name without track number) and are
never overwritten: a taken name with another length becomes " (2)", " (3)" ...
plan  -> /w/fold-nmb-plan.tsv + counts; apply -> moves, appends "folded<TAB>new<TAB>staged" to /w/fold-nmb-undo.tsv.
"""
import os
import re
import sqlite3
import sys

import mutagen

INC, JM = "/music/_incoming-nmb", "/music/Jason's Music"
PREFIX = re.compile(r"^\s*\d{1,3}(?:-\d{1,3})?\s*(?:[.)_-]\s*|\s+)(?=\S)")
COPYN = re.compile(r"\s*\(\d{1,2}\)$")
BAD = {"/": "-", "\\": "-", ":": " -", "*": "", "?": "", '"': "'", "<": "", ">": "", "|": "-"}
TOL = 3.0


def clean(s):
    for a, b in BAD.items():
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip(" .")


def key(s):
    s = re.sub(r"\.(mp3|flac|m4a|wav|ogg|aac)$", "", s.lower())
    s = COPYN.sub("", s)
    s = re.sub(r"\b(feat|ft|featuring)\b\.?", " ", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def tag(m, *ks):
    for k in ks:
        v = m.get(k) if m else None
        if v and str(v[0]).strip():
            return str(v[0]).strip()
    return ""


def look(path):
    stem, ext = os.path.splitext(os.path.basename(path))
    try:
        e, m = mutagen.File(path, easy=True), mutagen.File(path)
    except Exception:
        e = m = None
    a, t = tag(e, "artist", "albumartist"), tag(e, "title")
    name = f"{clean(a)} - {clean(t)}" if a and t else (clean(COPYN.sub("", PREFIX.sub("", stem))) or clean(stem))
    length = float(getattr(getattr(m, "info", None), "length", 0) or 0)
    return name[:180], ext.lower(), length, bool(a and t)


def plan():
    lib = {}
    db = sqlite3.connect("/w/library.db")
    for a, t, ln in db.execute("select artist, title, length from items"):
        lib.setdefault(key(f"{a or ''} - {t or ''}"), []).append(float(ln or 0))
    jm = {}
    for f in os.listdir(JM):
        jm.setdefault(key(os.path.splitext(f)[0]), []).append(f)
    jm_len = {}

    def jm_lengths(k):
        if k not in jm_len:
            out = []
            for f in jm.get(k, []):
                try:
                    out.append(float(mutagen.File(os.path.join(JM, f)).info.length))
                except Exception:
                    pass
            jm_len[k] = out
        return jm_len[k]

    taken = {f.lower() for f in os.listdir(JM)}
    rows, c = [], {"kept-library": 0, "kept-jm": 0, "fold": 0, "fold-untagged": 0}
    for f in sorted(os.listdir(INC)):
        p = os.path.join(INC, f)
        name, ext, ln, tagged = look(p)
        k = key(name)
        if tagged and any(abs(x - ln) <= TOL for x in lib.get(k, [])):
            rows.append(("kept-library", f, name + ext)); c["kept-library"] += 1; continue
        if any(abs(x - ln) <= TOL for x in jm_lengths(k)):
            rows.append(("kept-jm", f, name + ext)); c["kept-jm"] += 1; continue
        new, n = name + ext, 2
        while new.lower() in taken:
            new = f"{name} ({n}){ext}"; n += 1
        taken.add(new.lower())
        rows.append(("fold", f, new)); c["fold" if tagged else "fold-untagged"] += 1
    with open("/w/fold-nmb-plan.tsv", "w", encoding="utf-8") as fh:
        fh.write("".join("\t".join(r) + "\n" for r in rows))
    print(c)
    for r in [r for r in rows if r[0] == "fold"][:10]:
        print(" ", r[1], "->", r[2])


def apply():
    done = 0
    with open("/w/fold-nmb-undo.tsv", "a", encoding="utf-8") as undo:
        for line in open("/w/fold-nmb-plan.tsv", encoding="utf-8"):
            act, f, new = line.rstrip("\n").split("\t")
            if act != "fold":
                continue
            src, dst = os.path.join(INC, f), os.path.join(JM, new)
            if not os.path.exists(src) or os.path.exists(dst):
                print("skip", f); continue
            os.rename(src, dst)
            undo.write(f"folded\t{dst}\t{src}\n"); done += 1
    print("folded", done)


{"plan": plan, "apply": apply}[sys.argv[1]]()
