"""Find GHCN-Daily stations near home (NOAA NCEI search service) and print them as config snippets.

  python validation.py discover --radius-km 50
Only a helper for editing config.toml; nothing is stored.
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from urllib.parse import urlencode

from common import haversine_km

SEARCH = "https://www.ncei.noaa.gov/access/services/search/v1/data"
WANT = {"TMAX", "TMIN", "PRCP", "SNOW", "SNWD", "AWND"}


def search_url(lat: float, lon: float, radius_km: float, today: date) -> str:
    dlat = radius_km / 111.0
    dlon = radius_km / (111.0 * max(0.2, math.cos(math.radians(lat))))
    return SEARCH + "?" + urlencode({
        "dataset": "daily-summaries", "bbox": f"{lat + dlat:.3f},{lon - dlon:.3f},{lat - dlat:.3f},{lon + dlon:.3f}",
        "limit": 200, "startDate": (today - timedelta(days=30)).isoformat(), "endDate": today.isoformat(),
        "dataTypes": "PRCP,SNOW,TMAX"})


def parse_stations(answer: dict, lat: float, lon: float, radius_km: float, today: date) -> list:
    """[(distance_km, ghcnd_id, name, lat, lon, [recent useful data types])] nearest first, active in the last 60 days."""
    cutoff = (today - timedelta(days=60)).isoformat()
    out = []
    for r in answer.get("results", []):
        try:
            st = r["stations"][0]
            slon, slat = r["boundingPoints"][0]["coordinates"]
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        dist = haversine_km(lat, lon, slat, slon)
        if dist > radius_km:
            continue
        recent = sorted({d["id"] for d in st.get("dataTypes", []) if d.get("endDate", "") >= cutoff} & WANT)
        if recent:
            out.append((round(dist, 1), st.get("id"), st.get("name"), slat, slon, recent))
    return sorted(out)


def as_toml(rows: list) -> str:
    lines = []
    for dist, sid, name, slat, slon, types in rows:
        lines += ["[[station]]", f'id = "{sid}"', f'name = "{name}"', f"lat = {slat:.5f}", f"lon = {slon:.5f}",
                  f'ghcnd = "{sid}"', f'role = "neighbor"   # {dist} km, {",".join(types)}', ""]
    return "\n".join(lines)
