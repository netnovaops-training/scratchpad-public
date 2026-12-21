"""stations_final.py - build stations.json for /screen (Jason 12-17 picks + K-pop/J-pop + theme mixes).
The page is https, so browsers block plain-http streams: each station is looked up by name (Radio Browser), its
https version is tried first, and only streams that answer with audio over https are kept. No query strings saved."""
import json, urllib.request, urllib.parse
from stations_find import probe, UA
PICKS = {  # group: [station names, best first]
 "Top 40": ["181.FM - Power 181", ".977 Hitz", "100hitz - Top 40"], "Pop": ["Capital FM London", "181.FM - The Mix"],
 "R&B": ["Capital XTRA", "2000 FM - RnB & Hip-Hop", "181.FM - Old School HipHop/RnB"],
 "Jazz": ["101 SMOOTH JAZZ", ".977 Smooth Jazz", "Jazz24", "WBGO"], "Blues": ["1.FM - Blues Radio", "181.FM - True Blues"],
 "Contemporary": ["Heart UK", "181.FM - The Heart"], "80s": ["181.FM - Awesome 80's", "Heart 80s", ".977 80s"],
 "90s": ["181.FM - Star 90's", "Heart 90s"], "2000s": ["Heart 00s", "Absolute 00s"], "Drum and bass": ["Bassdrive", "Brokenbeats"],
 "Trance": ["1.FM - Amsterdam Trance", "TranceBase.FM"], "Relax": ["SomaFM Groove Salad", "Radio Paradise Mellow Mix", "SomaFM Drone Zone"],
 "K-pop": ["SBS PopAsia", "juka radio kpop"], "J-pop": ["LISTEN.moe Jpop", "J-Pop Sakura", "J1 GOLD"], "Anime": ["Gensokyo Radio", "Radio Anime24"],
 "Garden mix": ["SomaFM Groove Salad", "Your Classical - Relax", "Fluid Radio", "Radio Caprice - Acoustic Guitar"],
 "Beach mix": ["La Grosse Radio Reggae", "Chocolate FM", "Chill Radio"], "Travel mix": ["1.FM - Cafe Radio", "Radio Monte Carlo - Bossa Nova", "Radio Art - Bossa Nova"],
 "Cyber mix": ["Synthradio", "Laut.fm Vaporwave", "Lofi 24/7", "Nightwave Plaza"], "Steampunk mix": ["Jazz Radio Electro Swing", "Radio Caprice - Electro Swing"],
 "City mix": ["SomaFM Groove Salad", "Smooth Chill", "1.FM - Cafe Radio"], "Christmas": ["Sky Radio Christmas", "Christmas FM", "Classical Christmas FM"]}
def search(name):
    for host in ("de1", "nl1", "at1"):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(f"https://{host}.api.radio-browser.info/json/stations/byname/" + urllib.parse.quote(name) + "?order=votes&reverse=true&limit=4&hidebroken=true", headers=UA), timeout=20))
        except Exception: continue
    return []
out = {}
for g, names in PICKS.items():
    keep = []
    for n in names:
        for s in search(n):
            u = (s.get("url_resolved") or s.get("url") or "").split("?", 1)[0]
            for cand in ([u] if u.startswith("https") else ["https" + u[4:]]):
                ok, _ = probe(cand)
                if ok: keep.append({"name": s["name"].strip(), "url": cand}); break
            if keep and keep[-1]["name"] == s["name"].strip(): break
    out[g] = keep
    print(f"{g:14}", " | ".join(k["name"][:26] for k in keep) or "NONE", flush=True)
json.dump(out, open("stations.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
