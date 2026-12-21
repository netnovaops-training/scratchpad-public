"""music_names_plan.py (2026-12-19): one spelling per artist / album artist / album in the beets library.

Read-only on library.db; writes names-plan.tsv (id, field, old, new) for music_beet_modify.py.
Measured 12-19: 267 artist spelling groups (2,318 songs), e.g. DJ Tiesto / DJ Tiësto / dj tiesto,
Armin van Buuren / Armin Van Buuren. Navidrome reads TAGS, so canon.json (folder names only) did not help.

Same name = same key after: Unicode casefold, accents removed for Latin letters, "&" = "and",
punctuation/spaces ignored (non-Latin scripts kept as they are, so they never collapse into one key).
Winner per key (artist and album artist counted together, so both tags agree):
  1. the spelling used on songs that carry a MusicBrainz artist id (official name),
  2. else the most used spelling, 3. ties: has accents, then not all-lower/all-upper.
Albums: same rule per (album artist key, album key).
"""
import collections
import sqlite3
import sys
import unicodedata


def key(s):
    s = unicodedata.normalize("NFKD", (s or "").casefold())
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).replace("&", " and ")
    return "".join(ch for ch in s if ch.isalnum())


# Windows-safe stand-ins left by Synology Drive / old renames (12-19: "feat․" beat "feat." in run 1).
LOOKALIKE = {"\u2024": ".", "\u2044": "/", "\u2215": "/", "\uff1a": ":", "\uff02": '"', "\uff0a": "*",
             "\uff1f": "?", "\uff1c": "<", "\uff1e": ">", "\uff5c": "|", "\uf022": ":", "\ufffd": ""}


def fix(s):
    """Swap stand-in characters back to the real ones; strip the replacement char and extra spaces."""
    for a, b in LOOKALIKE.items():
        s = s.replace(a, b)
    return " ".join(s.split())


def pick(variants):
    """variants: {spelling: (songs, songs_with_mbid)} -> winning spelling.
    Order: no stand-in characters, MusicBrainz-tagged, most used, real accented letters, not all-lower/upper."""
    def score(v):
        n, mb = variants[v]
        accents = any(unicodedata.combining(c) for c in unicodedata.normalize("NFKD", v))
        return (fix(v) == v, mb, n, accents, not (v.islower() or v.isupper()))
    return fix(max(variants, key=score))


db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro&immutable=1", uri=True)
rows = db.execute("select id, artist, albumartist, album, mb_artistid, mb_albumartistid, title from items").fetchall()

names = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
for _, ar, aa, _, mba, mbaa, _ in rows:
    for v, mb in ((ar, mba), (aa, mbaa)):
        if v and key(v):
            names[key(v)][v][0] += 1
            names[key(v)][v][1] += bool(mb)
canon = {k: pick({v: tuple(c) for v, c in vs.items()}) for k, vs in names.items() if len(vs) > 1}

albums = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
for _, ar, aa, al, _, _, _ in rows:
    if al and key(al):
        albums[(key(aa or ar), key(al))][al][0] += 1
acanon = {k: pick({v: tuple(c) for v, c in vs.items()}) for k, vs in albums.items() if len(vs) > 1}

plan = []
for i, ar, aa, al, _, _, ti in rows:
    for field, v in (("artist", ar), ("albumartist", aa)):
        new = (canon.get(key(v)) or fix(v)) if v else None
        if new and new != v:
            plan.append((i, field, v, new))
    if al:
        new = acanon.get((key(aa or ar), key(al))) or fix(al)
        if new and new != al:
            plan.append((i, "album", al, new))
    if ti and fix(ti) != ti and fix(ti):
        plan.append((i, "title", ti, fix(ti)))

with open(sys.argv[2], "w") as f:
    for r in plan:
        f.write("\t".join(str(x).replace("\t", " ") for x in r) + "\n")
print("songs", len(rows), "| artist groups", len(canon), "| album groups", len(acanon), "| tag changes", len(plan),
      "| songs touched", len({r[0] for r in plan}))
print(collections.Counter(r[1] for r in plan))
for k in ("djtiesto", "arminvanbuuren", "oceanlab", "tiesto", "paulvandyk", "fosterthepeople"):
    if k in canon:
        print(f"  {k} -> {canon[k]}  (from {dict((v, c[0]) for v, c in names[k].items())})")
