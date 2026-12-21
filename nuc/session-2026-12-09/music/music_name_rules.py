#!/usr/bin/env python3
"""music_name_rules.py - step 1 of the naming fix (12-12, Jason: "Fix the naming and the artist and track names", 1+2+4+5).
Rule fixes to artist/title tags of every audio file in the Music share OUTSIDE Library (beets' tree) and #recycle,
so the beets MusicBrainz import (step 2) matches better and unmatched files still land with clean names.
Rules: "[Unknown Artist]"/empty artist + "Artist - Title" title -> split (or from the file name "Artist - Title.ext");
title starting with "Artist - " -> drop it; "08 - Title" / "08. Title" -> drop the number (only with a separator and a
space, so "19-2000" stays); " (12)" copy number at the end -> drop; "_" -> space; feat<U+2024> look-alike dot -> ".";
ALL CAPS titles -> Title Case. Nothing else is touched.
Run in music-sort (root, NFS): plan  -> /config/name-rules-plan.jsonl + counts + samples (writes nothing)
                               apply -> writes tags; undo lines (path + old values) appended to /config/name-rules-undo.jsonl
"""
import json, os, re, sys, collections
from mediafile import MediaFile

ROOT = "/music"
SKIP_TOP = {"Library", "#recycle", "Library-needs-a-look", "Traktor", "Music Vids", "@eaDir"}
EXT = {".mp3", ".flac", ".m4a", ".mp4", ".ogg", ".opus", ".wav", ".aiff", ".aif", ".wma", ".ape", ".wv"}
UNKNOWN = {"", "[unknown artist]", "unknown artist", "unknown", "<unknown>", "various", "various artists", "artist"}
SMALL = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "to", "vs", "feat", "ft"}


def tidy(s):
    s = (s or "").replace("․", ".").replace("_", " ")
    return re.sub(r"\s{2,}", " ", s).strip()


def title_case(s):
    words = s.lower().split(" ")
    return " ".join(w if (i and w in SMALL) else w[:1].upper() + w[1:] for i, w in enumerate(words))


def fix(path, artist, title):
    a0, t0 = artist or "", title or ""
    a, t = tidy(a0), tidy(t0)
    why = []
    t2 = re.sub(r"\.(mp3|flac|m4a|wav|ogg|wma)$", "", t, flags=re.I)
    t2 = re.sub(r"^you ?tube\s*-\s*", "", t2, flags=re.I)
    t2 = re.sub(r"^\d{1,3}\s*[.\-]?\s+(?=\S)", "", t2) if re.match(r"^\d{1,3}\s*[.\-]?\s+\D", t2) else t2
    if t2 != t and t2:
        t = t2; why.append("track no/ext/prefix")
    if a.lower() in UNKNOWN:
        if " - " in t and not re.search(r"\b(ft|feat)\b", t.split(" - ", 1)[1], re.I):   # "Title - X ft Y" = reversed: skip
            a, t = (x.strip() for x in t.split(" - ", 1)); why.append("split title")
        elif " - " not in t:
            stem = re.sub(r"^\d{1,3}\s*[.\-]?\s+(?=\D)", "", os.path.splitext(os.path.basename(path))[0])
            stem = re.sub(r"^you ?tube\s*-\s*", "", tidy(stem), flags=re.I)
            if " - " in stem:
                a, t2 = (tidy(x) for x in stem.split(" - ", 1))
                t = t or t2; why.append("artist from file name")
    if a and t.lower().startswith(a.lower() + " - "):
        t = t[len(a) + 3:].strip(); why.append("artist in title")
    t2 = re.sub(r"\s\(\d{1,3}\)$", "", t)
    if t2 != t and t2:
        t = t2; why.append("copy no")
    if len(t) > 4 and t.isupper() and not re.search(r"\d", t):   # codes like RU116 stay
        t = title_case(t); why.append("caps")
    if a0 != tidy(a0) or t0 != tidy(t0):
        why.append("tidy")
    if (a, t) != (a0, t0) and t:
        return a, t, why
    return None


def walk():
    for top in sorted(os.listdir(ROOT)):
        if top in SKIP_TOP or top.startswith("."):
            continue
        base = os.path.join(ROOT, top)
        if os.path.isfile(base):
            if os.path.splitext(top)[1].lower() in EXT:
                yield base
            continue
        for d, dirs, files in os.walk(base):
            dirs[:] = [x for x in dirs if x not in SKIP_TOP and not x.startswith(".")]
            for f in files:
                if os.path.splitext(f)[1].lower() in EXT:
                    yield os.path.join(d, f)


mode = sys.argv[1]
if mode == "plan":
    n, bad, why_c, out = 0, 0, collections.Counter(), []
    for p in walk():
        n += 1
        try:
            m = MediaFile(p)
        except Exception:
            bad += 1
            continue
        r = fix(p, m.artist, m.title)
        if r:
            a, t, why = r
            why_c.update(why)
            out.append({"path": p, "old": {"artist": m.artist, "title": m.title}, "new": {"artist": a, "title": t}, "why": why})
    with open("/config/name-rules-plan.jsonl", "w", encoding="utf-8") as fh:
        fh.write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out))
    print(f"files {n}, unreadable {bad}, to change {len(out)}; rules: {dict(why_c)}")
    for x in out[:: max(1, len(out) // 12)][:12]:
        print(f"  {x['old']['artist']!r} / {x['old']['title']!r}  ->  {x['new']['artist']!r} / {x['new']['title']!r}")
elif mode == "apply":
    done = err = 0
    with open("/config/name-rules-undo.jsonl", "a", encoding="utf-8") as undo:
        for line in open("/config/name-rules-plan.jsonl", encoding="utf-8"):
            x = json.loads(line)
            try:
                m = MediaFile(x["path"])
                undo.write(json.dumps({"path": x["path"], "old": {"artist": m.artist, "title": m.title}}, ensure_ascii=False) + "\n")
                undo.flush()
                m.artist, m.title = x["new"]["artist"], x["new"]["title"]
                m.save()
                done += 1
            except Exception as e:
                err += 1
                print("ERR", type(e).__name__, x["path"][:120])
    print(f"changed {done}, errors {err}")
