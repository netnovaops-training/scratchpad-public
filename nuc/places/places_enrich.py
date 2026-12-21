#!/usr/bin/env python3
"""places_enrich.py - add Google price ($-$$$$), stars and review count to the OSM "Places to eat" list.

Ticket P2-DB-places-eat-database-osm-base-list, Plan step 3 (built 2026-12-10 by the autopilot, NOT scheduled yet).

What it does, once a day per city:
  1. Reads web/public/tour/<city>/places.json (the weekly OSM base list from osm_places.py).
  2. Picks up to --limit (default 30) food places that have no fresh Google data: not chains first, then chains.
  3. One Google Places (New) Text Search per place, field mask id,priceLevel,rating,userRatingCount,location,
     biased to a 200 m circle around the OSM point. A result more than MAX_M metres away is a miss.
  4. Stores the answer in places_cache.json and writes the public places-google.json beside places.json
     (only entries younger than 30 days, which is how long Google's terms let us keep rating/price;
     place_id may be kept forever, so it never expires).

Why one call and not Text Search + Details (as the ticket's plan first said): Text Search (New) returns the same
fields when they are in the field mask, so Details would double the calls for nothing. Those fields bill as the
Enterprise tier, free up to 1,000 calls a month (Google's 2025-03 caps, noted on the ticket 11-28), so ALL cities
together stop at MONTH_CAP (950) a month (usage.json); with two cities run --limit 15 each (~900 a month).

The key comes ONLY from the environment (GOOGLE_PLACES_KEY), injected by `~/bin/pass run`; it is never printed,
logged or written. No key -> one "no key" line and exit 0, so a cron line can exist before Jason makes the key.

    python3 places_enrich.py vegas                # real run (needs GOOGLE_PLACES_KEY)
    python3 places_enrich.py vegas --fake         # no network, no key: fake answers, for tests and dry runs
    python3 places_enrich.py vegas --dry          # show what would be asked, call nothing, write nothing
"""
import argparse
import datetime as dt
import fcntl
import json
import math
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

WEB = Path(os.environ.get("PLACES_WEB", str(Path.home() / "nuc-homelab/web/public/tour")))
DATA = Path(os.environ.get("PLACES_DATA", str(Path.home() / "learning-src/data/places")))
CITY_NAME = {"vegas": "Las Vegas, NV", "capital": "Albany, NY"}
FOOD = ("restaurant", "cafe", "fast_food", "ice_cream")
KEEP_DAYS = 30          # Google terms: rating/price may be cached 30 days; place_id forever
DAY_CAP = 33            # hard ceiling per city per day, whatever --limit says
# Shared by ALL cities (usage.json). Added 2026-12-10 after the first dry runs: the per-city day cap alone let
# vegas + capital spend 2 x 30 x 30 = ~1,800 calls a month, almost double the 1,000 free Enterprise calls.
MONTH_CAP = 950
MAX_M = 250             # a "match" farther than this from the OSM point is treated as a miss
URL = "https://places.googleapis.com/v1/places:searchText"
MASK = "places.id,places.priceLevel,places.rating,places.userRatingCount,places.location"
PRICE = {"PRICE_LEVEL_FREE": 0, "PRICE_LEVEL_INEXPENSIVE": 1, "PRICE_LEVEL_MODERATE": 2,
         "PRICE_LEVEL_EXPENSIVE": 3, "PRICE_LEVEL_VERY_EXPENSIVE": 4}


class Stop(Exception):
    """Google said stop for this run (quota, bad key, forbidden): keep what we have, ask nothing more today."""


def key_of(row: dict) -> str:
    """Stable cache key for one base row: the OSM id when osm_places.py provides one, else name|lat|lon.

    The base rows had no OSM id on 2026-12-10 (fields n,k,c,d,a,chain,w,lat,lon), so the fallback is what runs
    today. lat/lon are rounded to 4 places (~10 m) so a tiny OSM edit does not orphan the cache entry.
    """
    if row.get("id"):
        return str(row["id"])
    return f'{row["n"].strip().lower()}|{row["lat"]:.4f}|{row["lon"]:.4f}'


def metres(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance in metres (equirectangular; plenty exact for a few hundred metres)."""
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot(x, math.radians(lat2 - lat1)) * 6371000


def fresh(entry: dict, now: dt.datetime) -> bool:
    """True while an entry's Google data (or its recorded miss) is younger than KEEP_DAYS."""
    try:
        return now - dt.datetime.fromisoformat(entry["t"]) < dt.timedelta(days=KEEP_DAYS)
    except (KeyError, ValueError, TypeError):
        return False


def expire(cache: dict, now: dt.datetime) -> int:
    """Drop rating/price/count (and miss marks) older than KEEP_DAYS; keep place_id. Returns how many expired."""
    n = 0
    for e in cache.values():
        if "t" in e and not fresh(e, now):
            for f in ("pl", "r", "rc", "t", "miss"):
                e.pop(f, None)
            n += 1
    return n


def pick(rows: list, cache: dict, now: dt.datetime, limit: int) -> list:
    """Food places with no fresh entry, not chains first, then by name (stable order between runs)."""
    todo = [r for r in rows if r.get("k") in FOOD and not fresh(cache.get(key_of(r), {}), now)]
    todo.sort(key=lambda r: (bool(r.get("chain")), r["n"].lower()))
    return todo[:limit]


def ask_google(row: dict, city: str, key: str) -> dict | None:
    """One Text Search (New). Returns the first place dict, None for no result. Raises Stop on 403/429."""
    body = {"textQuery": f'{row["n"]}, {CITY_NAME[city]}', "maxResultCount": 1,
            "locationBias": {"circle": {"center": {"latitude": row["lat"], "longitude": row["lon"]}, "radius": 200.0}}}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-Goog-Api-Key": key,
                                          "X-Goog-FieldMask": MASK})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            places = json.load(r).get("places") or []
    except urllib.error.HTTPError as ex:
        if ex.code in (401, 403, 429):
            # Only the status code is reported: Google's error body can echo request details.
            raise Stop(f"HTTP {ex.code}") from None
        raise
    return places[0] if places else None


def ask_fake(row: dict, city: str, key: str) -> dict | None:
    """--fake: deterministic answers with no network. Every 4th place misses, every 7th is 'too far'."""
    h = sum(map(ord, row["n"]))
    if h % 4 == 0:
        return None
    lat = row["lat"] + (0.01 if h % 7 == 0 else 0.0005)
    return {"id": f"fake{h}", "priceLevel": list(PRICE)[1 + h % 4], "rating": round(3 + (h % 20) / 10, 1),
            "userRatingCount": h % 900, "location": {"latitude": lat, "longitude": row["lon"]}}


def store(cache: dict, row: dict, place: dict | None, now: dt.datetime) -> str:
    """Record one answer. Returns 'hit', 'miss' or 'far'. A miss is kept with a time so it waits 30 days too."""
    e = cache.setdefault(key_of(row), {})
    e["t"] = now.isoformat(timespec="seconds")
    if place is None:
        e["miss"] = 1
        return "miss"
    loc = place.get("location") or {}
    if metres(row["lat"], row["lon"], loc.get("latitude", 0), loc.get("longitude", 0)) > MAX_M:
        e["miss"] = 1
        return "far"
    e.pop("miss", None)
    e["pid"] = place["id"]
    if place.get("priceLevel") in PRICE:
        e["pl"] = PRICE[place["priceLevel"]]
    if place.get("rating") is not None:
        e["r"] = place["rating"]
    if place.get("userRatingCount") is not None:
        e["rc"] = place["userRatingCount"]
    return "hit"


def write_json(path: Path, data, mode: int = 0o644) -> None:
    """Write to a temp file and rename, so a crash never leaves half a file for the page or the next run."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def load_cache(path: Path) -> dict:
    """Read the cache; an unreadable one is set aside as .bad (never deleted) and the run starts empty."""
    if not path.exists():
        return {"meta": {}, "places": {}}
    try:
        c = json.loads(path.read_text(encoding="utf-8"))
        c.setdefault("meta", {})
        c.setdefault("places", {})
        return c
    except ValueError:
        os.replace(path, path.with_name(path.name + ".bad"))
        print("cache unreadable, kept as .bad, starting empty", file=sys.stderr)
        return {"meta": {}, "places": {}}


def main(argv: list | None = None) -> int:
    """Run one city. Exit 0 also for 'no key' and a Google stop, so cron mail stays quiet; the log line says why."""
    ap = argparse.ArgumentParser()
    ap.add_argument("city", choices=sorted(CITY_NAME))
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--fake", action="store_true")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)
    now = dt.datetime.now().replace(microsecond=0)
    today = now.date().isoformat()

    rows = json.loads((WEB / a.city / "places.json").read_text(encoding="utf-8"))
    DATA.mkdir(parents=True, exist_ok=True)
    cpath = DATA / f"places_cache-{a.city}.json"
    lock = open(DATA / ".lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX)  # one lock for all cities: they share the month's budget in usage.json

    cache = load_cache(cpath)
    places, meta = cache["places"], cache["meta"]
    expired = expire(places, now)
    used = meta.get("used", 0) if meta.get("day") == today else 0
    upath, month = DATA / "usage.json", today[:7]
    try:
        usage = json.loads(upath.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        usage = {}
    month_used = usage.get("used", 0) if usage.get("month") == month else 0
    # a rerun the same day only spends what is left; and never past the shared month cap
    budget = max(0, min(min(a.limit, DAY_CAP) - used, MONTH_CAP - month_used))
    todo = pick(rows, places, now, budget)

    key = os.environ.get("GOOGLE_PLACES_KEY", "")
    if a.dry:
        print(f"{today} {a.city} dry: would ask {len(todo)} (left today {budget}), expired {expired}, "
              f"cached {len(places)}; first: {[r['n'] for r in todo[:5]]}")
        return 0
    if not a.fake and not key:
        print(f"{today} {a.city} no key (GOOGLE_PLACES_KEY unset): asked 0")
        return 0
    ask = ask_fake if a.fake else ask_google

    counts = {"hit": 0, "miss": 0, "far": 0, "error": 0}
    stop = ""
    for row in todo:
        try:
            counts[store(places, row, ask(row, a.city, key), now)] += 1
        except Stop as ex:
            stop = str(ex)
            break
        except (OSError, ValueError, KeyError) as ex:
            counts["error"] += 1  # one bad place does not end the run; it stays unfetched and comes up again
            print(f"{row['n']}: {type(ex).__name__}", file=sys.stderr)
        used += 1
        month_used += 1
    meta.update(day=today, used=used)
    write_json(upath, {"month": month, "used": month_used}, 0o600)

    write_json(cpath, cache, 0o600)
    public = {k: {f: e[f] for f in ("pl", "r", "rc") if f in e}
              for k, e in places.items() if fresh(e, now) and "miss" not in e}
    write_json(WEB / a.city / "places-google.json", {"source": "Google", "updated": today, "places": public})
    print(f"{today} {a.city} asked {sum(counts.values())} hit {counts['hit']} miss {counts['miss']} "
          f"far {counts['far']} error {counts['error']} expired {expired} shown {len(public)}"
          + (f" STOPPED {stop}" if stop else "") + (" (fake)" if a.fake else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
