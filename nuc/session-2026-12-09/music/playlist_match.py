"""Read-only dry run: match Jason's old .m3u playlists (Windows paths) to songs in Music/Library.

Run in the beets container (mounts /music ro, /config = ~/music-sort):
  python /config/playlist_match.py
Match order per entry: 1) file basename -> original NAS file proven to have a Library copy (retire-plan-part1/2.tsv),
2) normalized "artist - title" from the file name vs Library items, 3) unique title only.
Writes /config/playlist-match.tsv (list, entry, how, library path) and prints a per-list summary.
Also lists the album .m3u files (playlists that sit inside album folders) for removal review.
"""
import collections
import difflib
import os
import re
import sqlite3
import unicodedata

M = "/music"
LISTS = {
    "Best of my DNB": ["Jason's Music/Playlist/Best of my DNB.m3u"],
    "Best of my Trance": ["Jason's Music/Playlist/Best of my Trance.m3u"],
    "Best of the best": ["Jason's Music/Playlist/Best of the best.m3u"],
    "5 star DNB": ["SynologyDrive/New Music Backup/Playlists/5 _ DNB.m3u"],
    "5 star Trance": ["SynologyDrive/New Music Backup/Playlists/5 _ Trance.m3u"],
    "Best": ["SynologyDrive/New Music Backup/Playlists/Best.m3u"],
    "Drum and Bass 4 star and up": ["SynologyDrive/New Music Backup/Playlists/Drum and Bass 4 _ and up.m3u"],
    "Vocal Drum and Bass": ["SynologyDrive/New Music Backup/Playlists/Vocal Drum and Bass.m3u8"],
}


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\.(mp3|m4a|flac|wav|aac|ogg)$", "", s)
    s = re.sub(r"^\s*(\d+-)?\d{1,3}[\s.\-_]+", "", s)          # track numbers like "03 " or "2-22 "
    s = re.sub(r"\b(feat|ft)\b\.?.*?(?=-|$)", "", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def rd(p):
    with open(p, encoding="utf-8-sig", errors="surrogateescape") as f:
        return [l.strip() for l in f if l.strip() and not l.startswith("#")]


base2lib = {}
for t in ("retire-plan-part1.tsv", "retire-plan-part2.tsv"):
    for l in open(f"/config/{t}", encoding="utf-8", errors="surrogateescape"):
        st, src, cp = l.rstrip("\n").split("\t")
        if st == "proven":
            base2lib.setdefault(os.path.basename(src).lower(), cp)

src2lib = {}   # beets copy log: original -> Library copy (import2 = YouTube Music)
if os.path.exists("/config/srclog.tsv"):
    for l in open("/config/srclog.tsv", encoding="utf-8", errors="surrogateescape"):
        p = l.rstrip("\n").split("\t")
        if len(p) == 2:
            src2lib[os.path.basename(p[0]).lower()] = p[1]
            base2lib.setdefault(os.path.basename(p[0]).lower(), p[1])
kept = {}      # versions pass: binned file name -> the version it kept (path under /music)
for l in open("/config/versions-1211/music-versions-undo.tsv", encoding="utf-8", errors="surrogateescape"):
    p = l.rstrip("\n").split("\t")
    if len(p) == 3 and p[2].startswith("kept="):
        kept.setdefault(os.path.basename(p[1]).lower(), "/music/" + p[2][5:])

db = sqlite3.connect("file:/config/library.db?mode=ro", uri=True)
at, ti = {}, collections.defaultdict(list)
for p, a, t in db.execute("select path, artist, title from items"):
    p = "/music/Library/" + (p.decode(errors="surrogateescape") if isinstance(p, bytes) else p)
    at.setdefault(norm(f"{a} - {t}"), p)
    at.setdefault(norm(f"{t} - {a}"), p)
    ti[norm(t)].append(p)

keys = list(at)
out = open("/config/playlist-match.tsv", "w", encoding="utf-8", errors="surrogateescape")
print("list\tentries\tunique\tmatched\tmissing")
for name, files in LISTS.items():
    ents = []
    for f in files:
        if os.path.exists(f"{M}/{f}"):
            ents += rd(f"{M}/{f}")
    seen, hit, miss = set(), 0, 0
    for e in ents:
        b = e.replace("\\", "/").rsplit("/", 1)[-1]
        if b.lower() in seen:
            continue
        seen.add(b.lower())
        k = norm(b)
        lib, how = base2lib.get(b.lower()), "file"
        if not lib:
            lib, how = at.get(k), "artist-title"
        if not lib and b.lower() in kept:
            kp = kept[b.lower()]
            kb = os.path.basename(kp).lower()
            lib = kp if kp.startswith("/music/Library/") else base2lib.get(kb) or at.get(norm(kb))
            how = "kept-version"
        if not lib:
            c = ti.get(k.split(" - ")[-1]) or ti.get(k) or []
            lib, how = (c[0], "title") if len(c) == 1 else (None, "")
        if not lib and len(k) > 6:
            c = difflib.get_close_matches(k, keys, n=1, cutoff=0.86)
            lib, how = (at[c[0]], "closest") if c else (None, "")
        hit += bool(lib)
        miss += not lib
        out.write(f"{name}\t{b}\t{how if lib else 'MISSING'}\t{lib or ''}\n")
    print(f"{name}\t{len(ents)}\t{len(seen)}\t{hit}\t{miss}")

print("\nalbum m3u files:")
skip = {f for fs in LISTS.values() for f in fs}
n = 0
for d, ds, fs in os.walk(M):
    ds[:] = [x for x in ds if x not in ("#recycle", "@eaDir", "Library")]
    for f in fs:
        if f.lower().endswith((".m3u", ".m3u8")):
            rel = os.path.relpath(os.path.join(d, f), M)
            if rel not in skip:
                n += 1
                print(" ", rel)
print("album m3u total", n)
