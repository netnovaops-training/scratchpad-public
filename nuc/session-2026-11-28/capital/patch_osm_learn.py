"""patch_osm_learn.py - one-off (2026-11-28, T1101): osm_places.py also pulls museums, galleries, zoos, aquariums,
libraries, colleges and schools, and marks places OSM tags fee=no as free ("f": true). Run on the NUC."""
from pathlib import Path

p = Path.home() / "learning-src/osm_places.py"
s = p.read_text(encoding="utf-8")


def rep(old: str, new: str) -> None:
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


rep("""         f'nwr["tourism"~"^(viewpoint|picnic_site)$"]["name"]{bb};'""",
    """         f'nwr["tourism"~"^(viewpoint|picnic_site)$"]["name"]{bb};'
         # T1101 (2026-11-28): museums, zoos and schools for the "Museums and learning" kind
         f'nwr["tourism"~"^(museum|gallery|zoo|aquarium)$"]["name"]{bb};'
         f'nwr["amenity"~"^(library|college|university|school)$"]["name"]{bb};'""")
rep("""        kind = t.get("amenity") or t.get("leisure") or t.get("tourism")""",
    """        # tourism first: a museum building can also carry amenity=... ; food/learn amenities are matched below
        kind = t.get("tourism") if t.get("tourism") in ("museum", "gallery", "zoo", "aquarium") else \
            (t.get("amenity") or t.get("leisure") or t.get("tourism"))""")
rep("""                     "lat": round(lat, 5), "lon": round(lon, 5)})""",
    """                     "lat": round(lat, 5), "lon": round(lon, 5)})
        if t.get("fee") in ("no", "free"):  # OSM: no entry fee
            rows[-1]["f"] = True""")
rep("""    print(city, len(rows), "places:", food, "food,", len(rows) - food, "parks/views,", sum(not r["chain"] for r in rows), "not chains")""",
    """    learn = sum(r["k"] in ("museum", "gallery", "zoo", "aquarium", "library", "college", "university", "school") for r in rows)
    print(city, len(rows), "places:", food, "food,", learn, "museums/learning,", len(rows) - food - learn, "parks/views,",
          sum(not r["chain"] for r in rows), "not chains,", sum(bool(r.get("f")) for r in rows), "free")""")
p.write_text(s, encoding="utf-8")
print("patched", p)
