"""music_identify.py (2026-12-19): name songs whose tags are empty/junk by their AUDIO (AcoustID -> MusicBrainz).

Runs inside music-sort:2026-12-19 (fpcalc + pyacoustid; beets' own AcoustID app key from beetsplug.chroma):
  docker run --rm --entrypoint python3 -v nas_music_relay:/music:ro -v ~/music-sort:/config:ro \
    -v ~/music-fix-1219:/work music-sort:2026-12-19 /work/music_identify.py
Junk = empty artist or title, or text scraped from a web page ("watch-headline", "2conv", "href=").
Writes /work/identify.tsv: id, score, title, artist, mb_trackid, mb_artistid, album, path.
Only matches with score >= 0.85 and a recording title+artist are written; the rest go to identify-none.tsv.
Read-only on the music and the beets DB; tags are changed later by music_identify_apply.py (beet modify).
"""
import sqlite3
import time

import acoustid
from beetsplug.chroma import API_KEY

db = sqlite3.connect("file:/config/library.db?mode=ro", uri=True)
JUNK = ("watch-headline", "2conv", "href=")
rows = []
for i, a, t, p in db.execute("select id, artist, title, path from items"):
    p = p.decode(errors="replace") if isinstance(p, bytes) else p
    if not p.startswith("/"):
        p = "/music/Library/" + p  # beets 2.x stores paths relative to directory: /music/Library
    if not a or not t or any(x in ((a or "") + (t or "")).lower() for x in JUNK):
        rows.append((i, p))
print("junk songs:", len(rows), flush=True)

ok = open("/work/identify.tsv", "w")
bad = open("/work/identify-none.tsv", "w")
found = 0
for n, (i, p) in enumerate(rows, 1):
    try:
        dur, fp = acoustid.fingerprint_file(p)
        res = acoustid.lookup(API_KEY, fp, dur, meta="recordings releasegroups")
    except Exception as e:  # noqa: BLE001  one bad file never stops the run
        bad.write(f"{i}\terror {type(e).__name__}\t{p}\n")
        continue
    best = None
    for r in res.get("results", []):
        for rec in r.get("recordings") or []:
            if rec.get("title") and rec.get("artists"):
                cand = (r.get("score", 0), rec)
                if not best or cand[0] > best[0]:
                    best = cand
        if best:
            break
    if best and best[0] >= 0.85:
        sc, rec = best
        artist = "".join(a["name"] + a.get("joinphrase", "") for a in rec["artists"])
        rgs = rec.get("releasegroups") or []
        album = next((g["title"] for g in rgs if g.get("type") == "Album"), rgs[0]["title"] if rgs else "")
        clean = lambda s: s.replace("\t", " ").replace("\n", " ")
        ok.write("\t".join([str(i), f"{sc:.2f}", clean(rec["title"]), clean(artist), rec["id"],
                            rec["artists"][0].get("id", ""), clean(album), p]) + "\n")
        found += 1
    else:
        bad.write(f"{i}\t{'low ' + format(best[0], '.2f') if best else 'no match'}\t{p}\n")
    if n % 25 == 0:
        print(f"{n}/{len(rows)} identified {found}", flush=True)
        ok.flush()
        bad.flush()
    time.sleep(0.34)  # AcoustID allows 3 requests a second
print(f"done {len(rows)} identified {found}", flush=True)
