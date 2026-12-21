"""nd_final.py (2026-12-19): final music check - playlists, 12 random songs stream, cover share, totals."""
import json, urllib.request
H = {"X-Auth-Email": "user1@example.com"}
ND = "http://100.64.0.11:4533/"
P = "v=1.16.1&c=fix&f=json"
def api(v, q=""):
    return json.load(urllib.request.urlopen(urllib.request.Request(f"{ND}rest/{v}.view?{P}&{q}", headers=H)))["subsonic-response"]
def total(path):
    r = urllib.request.urlopen(urllib.request.Request(f"{ND}api/{path}", headers=H))
    return r.headers.get("X-Total-Count")
songs = api("getRandomSongs", "size=12")["randomSongs"]["song"]
ok = 0
for s in songs:
    r = urllib.request.urlopen(urllib.request.Request(f"{ND}rest/stream.view?{P}&id={s['id']}", headers={**H, "Range": "bytes=0-65535"}))
    b = r.read(65536); ok += len(b) > 10000
    print(" ", r.status, len(b), s.get("artist", "")[:22], "-", s["title"][:30], "| cover" if s.get("coverArt") else "")
print("streams ok", ok, "/", len(songs))
print("songs", total("song?_start=0&_end=1"), "| albums", total("album?_start=0&_end=1"),
      "| album artists", total("artist?_start=0&_end=1&role=albumartist"), "| missing", total("missing?_start=0&_end=1"))
