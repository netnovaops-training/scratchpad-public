"""stations_named.py - test well-known stations by name (2026-12-17), to replace spammy directory picks.
Prints name, country, bitrate and whether the stream answers with audio. Output: named.json."""
import json, urllib.request, urllib.parse
from stations_find import probe, UA
API = "https://de1.api.radio-browser.info/json/stations/byname/"
WANT = ["181.FM - Star 90's", "181.FM - The Mix", "181.FM - Power 181", "181.FM - Kickin' Country", "181.FM - The Heart",
        "181.FM - Awesome 80's", "181.FM - Old School HipHop/RnB", "181.FM - The Beat", "181.FM - Smooth Jazz",
        "Heart 00s", "Heart 90s", "Heart 80s", "Capital XTRA", "Smooth Jazz", "SomaFM Secret Agent", "SomaFM Drone Zone",
        "SomaFM Groove Salad", "Radio Paradise Main Mix", "Radio Paradise Mellow Mix", "1.FM - Amsterdam Trance",
        "Digitally Imported", "di.fm", ".977 Today's Hits", "Hits Radio", "Absolute 00s", "Absolute 90s", "Absolute 80s",
        "KISS 92.5", "Z100", "Jazz24", "WBGO", "Bassdrive", "Blues Radio"]
out = []
for w in WANT:
    rows = []
    for host in ("de1", "nl1", "at1"):
        try:
            rows = json.load(urllib.request.urlopen(urllib.request.Request(API.replace("de1", host) + urllib.parse.quote(w) + "?order=votes&reverse=true&limit=3&hidebroken=true", headers=UA), timeout=20)); break
        except Exception:
            continue
    for s in rows[:2]:
        url = s.get("url_resolved") or s.get("url"); ok, ct = probe(url)
        out.append({"q": w, "name": s["name"].strip(), "country": s.get("countrycode"), "bitrate": s.get("bitrate"), "ok": ok, "url": url, "tags": s.get("tags", "")[:60]})
        print(("OK " if ok else "-- ") + f"{w!r}: {s['name'].strip()[:50]} ({s.get('countrycode')}, {s.get('bitrate')}k)")
json.dump(out, open("named.json", "w"), indent=1)
