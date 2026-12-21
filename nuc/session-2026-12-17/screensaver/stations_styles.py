"""stations_styles.py - K-pop, J-pop and per-theme music stations for /screen (2026-12-17).
Jason 12-17: music variations per chosen theme, "include kpop and jpop". Same Radio Browser search and audio probe as
stations_find.py; URLs saved without query strings (one stream carried a token). Output: styles.json."""
import json, urllib.request, urllib.parse
from stations_find import probe, UA
TAGS = {"K-pop": "k-pop", "J-pop": "j-pop", "Anime": "anime", "Synthwave (cyber)": "synthwave", "Lofi (cyber)": "lofi",
        "Electro swing (steampunk)": "electro swing", "Reggae (beach)": "reggae", "Tropical (beach)": "tropical house",
        "Bossa nova (travel)": "bossa nova", "World (travel)": "world music", "Acoustic (garden)": "acoustic",
        "Classical (garden)": "classical", "Christmas": "christmas"}
out = {}
for name, tag in TAGS.items():
    rows = []
    for host in ("de1", "nl1", "at1"):
        try:
            q = urllib.parse.urlencode({"tag": tag, "order": "votes", "reverse": "true", "hidebroken": "true", "limit": 15})
            rows = json.load(urllib.request.urlopen(urllib.request.Request(f"https://{host}.api.radio-browser.info/json/stations/search?{q}", headers=UA), timeout=20)); break
        except Exception:
            continue
    good = []
    for s in rows:
        url = s.get("url_resolved") or s.get("url")
        if not url or s.get("codec", "").upper() not in ("MP3", "AAC", "AAC+", "OGG"): continue
        ok, _ = probe(url)
        if ok: good.append({"name": s["name"].strip(), "country": s.get("countrycode", ""), "bitrate": s.get("bitrate"), "url": url.split("?", 1)[0]})
        if len(good) == 4: break
    out[name] = good
    print(name, "->", " | ".join(f"{g['name'][:40]} ({g['country']}, {g['bitrate']}k)" for g in good) or "NONE", flush=True)
json.dump(out, open("styles.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
