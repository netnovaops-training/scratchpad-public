"""music_covers_find.py (2026-12-19): find a front cover for every song that has none, then list it for embedding.

Runs in music-sort:2026-12-19 (requests, Pillow), network on:
  docker run --rm --entrypoint python3 -v ~/music-sort:/config:ro -v ~/music-fix-1219:/work \
    music-sort:2026-12-19 /work/music_covers_find.py /work/nocover-ids
Input: beets item ids with no embedded art (from Navidrome's has_cover_art, see the run notes).
Sources, in order, first hit wins:
  1. Cover Art Archive by the song's MusicBrainz release id (official artwork),
  2. Deezer track search, 3. iTunes track search  -- only when BOTH artist and title match (normalised).
Images saved once per album to /work/covers/<sha1>.jpg (max 1200 px, JPEG q90).
Writes /work/covers.tsv: id, image path, source. Embedding is done by `beet embedart` afterwards.
"""
import hashlib
import io
import os
import re
import sqlite3
import sys
import time
import unicodedata
import urllib.parse

import requests
from PIL import Image

UA = {"User-Agent": "home-music-fix/1.0 (personal library tidy-up)"}
OUT = "/work/covers"
os.makedirs(OUT, exist_ok=True)


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").casefold())
    s = "".join(c for c in s if not unicodedata.combining(c)).replace("&", " and ")
    s = re.sub(r"\(.*?\)|\[.*?\]", " ", s)              # (Original Mix), [HQ] ...
    s = re.sub(r"\b(feat|ft|featuring)\b.*", " ", s)
    return "".join(c for c in s if c.isalnum())


def save(url, key):
    path = f"{OUT}/{hashlib.sha1(key.encode()).hexdigest()}.jpg"
    if os.path.exists(path):
        return path
    r = requests.get(url, headers=UA, timeout=30)
    if r.status_code != 200 or len(r.content) < 2000:
        return None
    im = Image.open(io.BytesIO(r.content)).convert("RGB")
    im.thumbnail((1200, 1200))
    im.save(path, "JPEG", quality=90)
    return path


def caa(release):
    try:
        return save(f"https://coverartarchive.org/release/{release}/front-1200", "caa:" + release)
    except Exception:  # noqa: BLE001
        return None


def deezer(artist, title):
    q = f'artist:"{artist}" track:"{title}"'
    r = requests.get("https://api.deezer.com/search?" + urllib.parse.urlencode({"q": q, "limit": 10}), headers=UA, timeout=20)
    for t in (r.json().get("data") or []):
        if norm(t.get("title")) == norm(title) and norm(t["artist"]["name"]) == norm(artist):
            al = t.get("album") or {}
            if al.get("cover_xl"):
                return save(al["cover_xl"], f"dz:{al.get('id')}")
    return None


def itunes(artist, title):
    r = requests.get("https://itunes.apple.com/search?" + urllib.parse.urlencode(
        {"term": f"{artist} {title}", "entity": "song", "limit": 10}), headers=UA, timeout=20)
    for t in (r.json().get("results") or []):
        if norm(t.get("trackName")) == norm(title) and norm(t.get("artistName")) == norm(artist) and t.get("artworkUrl100"):
            return save(t["artworkUrl100"].replace("100x100bb", "1200x1200bb"), f"it:{t.get('collectionId')}")
    return None


ids = [int(x) for x in open(sys.argv[1]).read().split()]
db = sqlite3.connect("file:/config/library.db?mode=ro", uri=True)
done = {}
if os.path.exists("/work/covers.tsv"):
    for ln in open("/work/covers.tsv"):
        done[int(ln.split("\t")[0])] = True
out = open("/work/covers.tsv", "a")
miss = open("/work/covers-none.tsv", "a")
by_rel = {}
found = 0
for n, i in enumerate(ids, 1):
    if i in done:
        continue
    row = db.execute("select artist, title, mb_albumid, album from items where id=?", (i,)).fetchone()
    if not row:
        continue
    artist, title, rel, album = row
    img, src = None, ""
    try:
        if rel:
            img = by_rel.get(rel) or caa(rel)
            by_rel[rel], src = img, "caa"
        if not img and artist and title:
            img, src = deezer(artist, title), "deezer"
            time.sleep(0.15)
        if not img and artist and title:
            img, src = itunes(artist, title), "itunes"
            time.sleep(3.1)  # iTunes allows ~20 searches a minute
    except Exception as e:  # noqa: BLE001  one song failing never stops the run
        miss.write(f"{i}\terror {type(e).__name__}\n")
        continue
    if img:
        out.write(f"{i}\t{img}\t{src}\n")
        found += 1
    else:
        miss.write(f"{i}\tnone\t{artist} - {title}\n")
    if n % 50 == 0:
        out.flush()
        miss.flush()
        print(f"{n}/{len(ids)} found {found}", flush=True)
print(f"done {len(ids)} found {found}", flush=True)
