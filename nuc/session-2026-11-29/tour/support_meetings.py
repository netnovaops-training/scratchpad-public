#!/usr/bin/env python3
"""support_meetings.py <city> [out.json] -- build the Support tab data for tour.example.com/<city>/.

Reads public meeting feeds and a hand-kept list, keeps every item only while it is valid, and writes one JSON file:
  * AA: the intergroup's Meeting Guide / TSML feed (wp-admin/admin-ajax.php?action=meetings).
  * NA: the BMLT aggregator (all NA BMLT servers), searched by radius around the city.
  * Groups and classes: support_curated_<city>.json beside this script, each item with a verify_by date.

Expiry ("stateless" data, nothing kept past its use):
  * a meeting gets valid_until = now + 14 days each time a feed lists it. If a feed fails, the meetings from the
    last good file stay until their own valid_until, then drop out. Nothing is kept forever.
  * a curated item is shown only until its verify_by date; after that it goes to support_review_<city>.txt for
    Jason, never the page.
The page hides anything past valid_until as well, so a stale file cannot show stale items.

Privacy: this only publishes public listings. The page keeps a visitor's favorites in their own browser; nothing
about who looks at which group reaches the server.

Outcome log:
  2026-11-29 feeds checked from the NUC: nenyaa.org 1,374 AA meetings (Albany 322, Saratoga 88, Rensselaer 54,
  Hometown 52); lvcentraloffice.org 1,159; BMLT aggregator answers for both cities.
"""
import datetime as dt
import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
UA = "Mozilla/5.0 (tour support list; home server, weekly)"
KEEP_DAYS = 14

CITIES = {
    "capital": {
        "aa": "https://nenyaa.org/wp-admin/admin-ajax.php?action=meetings",
        "aa_page": "https://nenyaa.org/meetings/",
        "aa_regions": {"Albany County", "Rensselaer County", "Hometown County", "Saratoga County"},
        "center": (42.6526, -73.7562), "na_miles": 30,
        "tz": "America/New_York",
    },
    "vegas": {
        "aa": "https://www.lvcentraloffice.org/wp-admin/admin-ajax.php?action=meetings",
        "aa_page": "https://www.lvcentraloffice.org/meetings/",
        "aa_regions": None,  # the whole feed is the Las Vegas area
        "center": (36.1699, -115.1398), "na_miles": 25,
        "tz": "America/Los_Angeles",
    },
}

# TSML type codes -> the page's filter tags.
TSML_TAGS = {"O": "open", "C": "closed", "X": "wheelchair", "S": "spanish", "W": "women", "M": "men",
             "LGBTQ": "lgbtq", "G": "lgbtq", "L": "lgbtq", "BE": "newcomer", "B": "big book", "ST": "steps",
             "SP": "speaker", "D": "discussion", "Y": "young people", "SEN": "seniors"}
# BMLT format keys (world format codes vary a little by server; these are the common ones).
BMLT_TAGS = {"O": "open", "C": "closed", "WC": "wheelchair", "Sp": "spanish", "ES": "spanish", "W": "women",
             "M": "men", "GL": "lgbtq", "LGBTQ+": "lgbtq", "LGBT": "lgbtq", "BEG": "newcomer", "Beg": "newcomer",
             "St": "steps", "Sp ": "speaker", "D": "discussion", "Y": "young people"}


def now_utc():
    return dt.datetime.now(dt.timezone.utc)


def iso(t):
    return t.replace(microsecond=0).isoformat()


def get_json(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def aa(city, until):
    c = CITIES[city]
    out = []
    for m in get_json(c["aa"]):
        if c["aa_regions"] and m.get("region") not in c["aa_regions"]:
            continue
        types = m.get("types") or []
        att = m.get("attendance_option") or "in_person"
        if att == "inactive" or "TC" in types:
            continue
        if m.get("day") in (None, "") or not m.get("time"):
            continue  # "by appointment" rows have no day/time
        tags = sorted({TSML_TAGS[t] for t in types if t in TSML_TAGS})
        town = town_of(m.get("formatted_address") or "")
        out.append({
            "id": f"aa-{m.get('id')}", "kind": "AA", "name": m.get("name") or "AA meeting",
            "day": int(m["day"]), "time": m["time"][:5], "end": (m.get("end_time") or "")[:5],
            "town": town, "region": (m.get("region") or "").replace(" County", ""),
            "place": clean(m.get("location")), "address": clean(m.get("formatted_address")),
            "lat": _f(m.get("latitude")), "lon": _f(m.get("longitude")),
            "inperson": att in ("in_person", "hybrid"), "online": att in ("online", "hybrid"),
            "tags": tags, "url": m.get("url") or c["aa_page"], "source": "AA " + urllib.parse.urlparse(c["aa"]).netloc,
            "valid_until": until,
        })
    return out


def na(city, until):
    c = CITIES[city]
    lat, lon = c["center"]
    q = urllib.parse.urlencode({
        "switcher": "GetSearchResults", "lat_val": lat, "long_val": lon, "geo_width": c["na_miles"],
        "data_field_key": "id_bigint,meeting_name,weekday_tinyint,start_time,location_text,location_street,"
                          "location_municipality,location_province,latitude,longitude,formats,venue_type,"
                          "virtual_meeting_link,root_server_uri,duration_time",
    })
    out = []
    for m in get_json("https://aggregator.bmltenabled.org/main_server/client_interface/json/?" + q, timeout=90):
        fmts = [f.strip() for f in (m.get("formats") or "").split(",") if f.strip()]
        if "TC" in fmts:
            continue
        vt = str(m.get("venue_type") or "1")  # 1 in person, 2 virtual, 3 hybrid
        town = m.get("location_municipality") or ""
        out.append({
            "id": f"na-{hashlib.sha1((m.get('root_server_uri') or '').encode()).hexdigest()[:6]}-{m.get('id_bigint')}",
            "kind": "NA",
            "name": m.get("meeting_name") or "NA meeting",
            "day": (int(m.get("weekday_tinyint") or 1) - 1) % 7, "time": (m.get("start_time") or "")[:5],
            "end": _end((m.get("start_time") or "")[:5], m.get("duration_time") or ""),
            "town": town, "region": m.get("location_province") or "",
            "place": "" if vt == "2" else clean(m.get("location_text")),
            "address": "" if vt == "2" else clean(", ".join(x for x in (m.get("location_street"), town) if x)),
            "lat": _f(m.get("latitude")), "lon": _f(m.get("longitude")),
            "inperson": vt in ("1", "3"), "online": vt in ("2", "3"),
            "tags": sorted({BMLT_TAGS[f] for f in fmts if f in BMLT_TAGS}),
            "url": "https://www.na.org/meetingsearch/", "source": "NA (BMLT)",
            "valid_until": until,
        })
    return out


# Online rooms put Zoom ids and passwords in the place field. The page links to the official listing instead of
# copying room credentials: a public guide should not spread them further (2026-11-29, first NA run showed one).
SECRETISH = re.compile(r"\b(pass(word|code)?|pwd|pin|meeting id|zoom id|id)\b\s*[:#]|\b(password|passcode|zoom)\b|\+?\d[\d \-]{8,}", re.I)


def clean(text):
    t = (text or "").strip()
    return "" if SECRETISH.search(t) else t


def town_of(addr):
    """'12 Main St, Troy, NY 12180, USA' -> 'Troy'. The part just before 'NY 12180' is the town."""
    parts = [p.strip() for p in addr.split(",")]
    for i, p in enumerate(parts):
        if re.fullmatch(r"[A-Z]{2}( \d{5}(-\d{4})?)?", p) and i > 0:
            return parts[i - 1]
    return ""


def _f(v):
    try:
        return round(float(v), 5)
    except (TypeError, ValueError):
        return None


def _end(start, dur):
    """'19:00' + '01:30:00' -> '20:30'; '' when either is missing (the page then assumes 60 minutes)."""
    try:
        h, mi = map(int, start.split(":")); dh, dm = map(int, dur.split(":")[:2])
    except ValueError:
        return ""
    t = (h * 60 + mi + dh * 60 + dm) % (24 * 60)
    return f"{t // 60:02d}:{t % 60:02d}"


GEOCACHE = HERE / "support_geocache.json"


def geocode(addr, cache):
    """Address -> [lat, lon] with OpenStreetMap Nominatim, cached forever in support_geocache.json (1 call per new
    address, 1.1 s apart, per the Nominatim usage policy). None when not found; the item then has no distance."""
    if addr in cache:
        return cache[addr]
    import time
    time.sleep(1.1)
    q = urllib.parse.urlencode({"q": addr, "format": "json", "limit": 1, "countrycodes": "us"})
    try:
        r = get_json("https://nominatim.openstreetmap.org/search?" + q, timeout=30)
        cache[addr] = [round(float(r[0]["lat"]), 5), round(float(r[0]["lon"]), 5)] if r else None
    except Exception as e:  # geocoding is a nicety: the item still shows, just without distance
        print(f"geocode failed for {addr!r}: {e}")
        return None
    return cache[addr]


def curated(city, now):
    p = HERE / f"support_curated_{city}.json"
    if not p.exists():
        return [], []
    items = json.loads(p.read_text(encoding="utf-8"))
    keep, stale = [], []
    cache = json.loads(GEOCACHE.read_text(encoding="utf-8")) if GEOCACHE.exists() else {}
    for it in items:
        vb = dt.datetime.fromisoformat(it["verify_by"]).replace(tzinfo=dt.timezone.utc)
        if it.get("address") and it.get("lat") is None:
            ll = geocode(it["address"], cache)
            if ll:
                it["lat"], it["lon"] = ll
        (keep if vb > now else stale).append({**it, "valid_until": iso(vb)})
    GEOCACHE.write_text(json.dumps(cache, indent=0), encoding="utf-8")
    return keep, stale


def main():
    city = sys.argv[1]
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.home() / f"nuc-homelab/web/public/tour/{city}/support.json"
    now = now_utc()
    until = iso(now + dt.timedelta(days=KEEP_DAYS))
    old = {}
    if out.exists():
        try:
            old = {m["id"]: m for m in json.loads(out.read_text(encoding="utf-8")).get("meetings", [])}
        except (ValueError, KeyError):
            old = {}
    meetings, errors = {}, []
    for name, fn in (("AA", aa), ("NA", na)):
        try:
            got = fn(city, until)
            meetings.update({m["id"]: m for m in got})
            print(f"{name}: {len(got)}")
        except Exception as e:  # one feed down must not empty the page: old items stay until their own expiry
            errors.append(f"{name}: {type(e).__name__}: {e}")
            kept = {k: v for k, v in old.items() if v["kind"] == name and v["valid_until"] > iso(now)}
            meetings.update(kept)
            print(f"{name}: FEED FAILED, kept {len(kept)} from last file ({errors[-1]})")
    groups, stale = curated(city, now)
    data = {"built": iso(now), "city": city, "meetings": sorted(meetings.values(), key=lambda m: (m["day"], m["time"])),
            "groups": groups, "errors": errors}
    fd, tmp = tempfile.mkstemp(dir=out.parent, prefix=".support-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.chmod(tmp, 0o644)
    os.replace(tmp, out)
    (HERE / f"support_review_{city}.txt").write_text(
        "".join(f"{s['verify_by']}  {s['name']}  {s['url']}\n" for s in stale), encoding="utf-8")
    print(f"wrote {out}: {len(meetings)} meetings, {len(groups)} groups, {len(stale)} need review")
    return 1 if len(errors) == 2 else 0


if __name__ == "__main__":
    sys.exit(main())
