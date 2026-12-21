"""music_artist_images.py (2026-12-19): ask Navidrome to fetch a picture + bio for every artist in the index.

Navidrome fetches artist images lazily (only when an artist page is opened). This calls getArtistInfo2 once
per artist, gently (about 3 a second), so every artist page and app list already has its picture.
Runs on the NUC (trusted source for Navidrome's ExtAuth header):  python3 -I music_artist_images.py
Prints: artists, with image after, without.
"""
import json
import time
import urllib.parse
import urllib.request

ND = "http://100.64.0.11:4533/rest/"
H = {"X-Auth-Email": "user1@example.com"}


def api(view, **params):
    q = urllib.parse.urlencode({"v": "1.16.1", "c": "artist-images", "f": "json", **params})
    req = urllib.request.Request(f"{ND}{view}.view?{q}", headers=H)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["subsonic-response"]


artists = [a for ix in api("getArtists")["artists"].get("index", []) for a in ix.get("artist", [])]
withimg = fail = 0
for n, a in enumerate(artists, 1):
    try:
        info = api("getArtistInfo2", id=a["id"]).get("artistInfo2", {})
        withimg += bool(info.get("largeImageUrl") or info.get("mediumImageUrl"))
    except Exception:  # noqa: BLE001 - one artist failing never stops the run
        fail += 1
    if n % 200 == 0:
        print(f"{n}/{len(artists)} with image {withimg}", flush=True)
    time.sleep(0.3)
print(f"artists {len(artists)} | with image {withimg} | without {len(artists) - withimg - fail} | errors {fail}")
