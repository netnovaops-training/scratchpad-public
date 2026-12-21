#!/usr/bin/env python3
"""city_weather.py - 3-day forecast for the city pages' weather strip, from the free US National Weather Service API
(api.weather.gov, no key; it asks for a User-Agent). T1094, 2026-11-28.

    python3 city_weather.py 36.1699 -115.1398 ~/nuc-homelab/web/public/tour/vegas/weather.json

Writes [{"name","t","day","sky","rain"}, ...] (first 6 periods). On any error it keeps the old file and exits 1,
so the page shows yesterday's forecast instead of nothing.
"""
import json
import sys
import urllib.request
from pathlib import Path

UA = {"User-Agent": "community-events-map/1.0", "Accept": "application/geo+json"}


def get(url: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.load(r)


def main() -> None:
    lat, lon, out = sys.argv[1], sys.argv[2], Path(sys.argv[3]).expanduser()
    periods = get(get(f"https://api.weather.gov/points/{lat},{lon}")["properties"]["forecast"])["properties"]["periods"][:6]
    rows = [{"name": p["name"], "t": p["temperature"], "day": p["isDaytime"], "sky": p["shortForecast"],
             "rain": (p.get("probabilityOfPrecipitation") or {}).get("value")} for p in periods]
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows))
    tmp.chmod(0o644)
    tmp.replace(out)
    print(out.name, len(rows), "periods")


if __name__ == "__main__":
    main()
