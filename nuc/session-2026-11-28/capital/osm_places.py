#!/usr/bin/env python3
"""osm_places.py - T1092 (2026-11-28): restaurants, cafes, parks and viewpoints from OpenStreetMap for the city pages' "Places to eat".

Jason 11-28: scenes (LGBTQ+, Asian, soul food, vegan, dairy-free, high protein, under 40, 40+) for paid places too,
with $ $$ $$$, building a full database of the area slowly. Step 1 (this file): the free base list from OSM via the
Overpass API (one query per city, ODbL: credit "OpenStreetMap contributors"). Prices/ratings come later from Google
Places (Jason chose OSM + Google, slow refresh to stay in the free tier).

    python3 osm_places.py vegas OUT.json
    python3 osm_places.py capital OUT.json
"""
import json
import sys
import urllib.parse
import urllib.request

CITIES = {
    "vegas": {"bbox": (35.95, -115.40, 36.33, -114.92),
              "areas": {"The Strip": (36.115, -115.173), "Downtown": (36.169, -115.142), "Chinatown": (36.126, -115.200),
                        "Henderson": (36.03, -115.05), "Summerlin": (36.17, -115.31), "North Las Vegas": (36.24, -115.12),
                        "East Las Vegas": (36.16, -115.06), "Southwest": (36.05, -115.25), "University District": (36.105, -115.14),
                        "Northwest": (36.25, -115.25)}},
    "capital": {"bbox": (42.55, -74.05, 42.90, -73.60),
                "areas": {"Albany": (42.652, -73.757), "Troy": (42.728, -73.69), "Hometown": (42.814, -73.94),
                          "Colonie": (42.72, -73.83), "Guilderland": (42.70, -73.90), "Delmar": (42.62, -73.83),
                          "Clifton Park": (42.86, -73.77), "Cohoes": (42.774, -73.70), "Rensselaer": (42.64, -73.74)}},
}
DIET = ("vegan", "vegetarian", "lactose_free", "gluten_free", "halal", "kosher")


def main() -> None:
    city, out = sys.argv[1], sys.argv[2]
    s, w, n, e = CITIES[city]["bbox"]
    bb = f"({s},{w},{n},{e})"
    # Food places, plus parks and places to sit back (Jason 11-28: "parks and areas to chill").
    q = ('[out:json][timeout:280];('
         f'nwr["amenity"~"^(restaurant|cafe|fast_food|ice_cream)$"]["name"]{bb};'
         f'nwr["leisure"~"^(park|garden|nature_reserve)$"]["name"]{bb};'
         f'nwr["tourism"~"^(viewpoint|picnic_site)$"]["name"]{bb};'
         # T1101 (2026-11-28): museums, zoos and schools for the "Museums and learning" kind
         f'nwr["tourism"~"^(museum|gallery|zoo|aquarium)$"]["name"]{bb};'
         f'nwr["amenity"~"^(library|college|university|school)$"]["name"]{bb};'
         ');out center tags;')
    els = None
    for host in ("https://overpass-api.de", "https://overpass.kumi.systems", "https://overpass.private.coffee"):
        try:  # public mirrors; the main one answers 502 when busy (seen 11-28), so try the next
            req = urllib.request.Request(host + "/api/interpreter", data=urllib.parse.urlencode({"data": q}).encode(),
                                         headers={"User-Agent": "community-events-map/1.0"})
            with urllib.request.urlopen(req, timeout=300) as r:
                els = json.load(r)["elements"]
            break
        except (OSError, ValueError) as ex:
            print(host, "failed:", ex, file=sys.stderr)
    if els is None:
        raise SystemExit("all Overpass mirrors failed")
    areas = CITIES[city]["areas"]
    rows = []
    for el in els:
        t = el.get("tags", {})
        lat = el.get("lat") or el.get("center", {}).get("lat")
        lon = el.get("lon") or el.get("center", {}).get("lon")
        if lat is None:
            continue
        area = min(areas, key=lambda a: (areas[a][0] - lat) ** 2 + ((areas[a][1] - lon) * 0.8) ** 2)
        web = t.get("website") or t.get("contact:website") or ""
        # tourism first: a museum building can also carry amenity=... ; food/learn amenities are matched below
        kind = t.get("tourism") if t.get("tourism") in ("museum", "gallery", "zoo", "aquarium") else             (t.get("amenity") or t.get("leisure") or t.get("tourism"))
        rows.append({"n": t["name"], "k": kind, "c": [c.strip() for c in t.get("cuisine", "").split(";") if c.strip()],
                     "d": [d for d in DIET if t.get("diet:" + d) in ("yes", "only")], "a": area,
                     "chain": bool(t.get("brand") or t.get("brand:wikidata")), "w": web if web.startswith("http") else "",
                     "lat": round(lat, 5), "lon": round(lon, 5)})
        if t.get("fee") in ("no", "free"):  # OSM: no entry fee
            rows[-1]["f"] = True
    rows.sort(key=lambda r: r["n"].lower())
    json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    food = sum(r["k"] in ("restaurant", "cafe", "fast_food", "ice_cream") for r in rows)
    learn = sum(r["k"] in ("museum", "gallery", "zoo", "aquarium", "library", "college", "university", "school") for r in rows)
    print(city, len(rows), "places:", food, "food,", learn, "museums/learning,", len(rows) - food - learn, "parks/views,",
          sum(not r["chain"] for r in rows), "not chains,", sum(bool(r.get("f")) for r in rows), "free")


if __name__ == "__main__":
    main()
