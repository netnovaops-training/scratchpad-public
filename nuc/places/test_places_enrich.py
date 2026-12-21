#!/usr/bin/env python3
"""Tests for places_enrich.py: no network, no key, temp folders only (PLACES_WEB / PLACES_DATA point at them).

    python3 test_places_enrich.py
"""
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="places-test-"))
os.environ["PLACES_WEB"] = str(TMP / "web")
os.environ["PLACES_DATA"] = str(TMP / "data")
os.environ.pop("GOOGLE_PLACES_KEY", None)
sys.path.insert(0, str(Path(__file__).parent))
import places_enrich as pe  # noqa: E402

ROWS = ([{"n": f"Place {i}", "k": "restaurant", "chain": i % 3 == 0, "lat": 36.1 + i / 1000, "lon": -115.1}
         for i in range(60)] + [{"n": "Some Park", "k": "park", "chain": False, "lat": 36.2, "lon": -115.2}])
(TMP / "web/vegas").mkdir(parents=True)
(TMP / "web/vegas/places.json").write_text(json.dumps(ROWS))
CACHE = TMP / "data/places_cache-vegas.json"
PUB = TMP / "web/vegas/places-google.json"
fails = 0


def check(name: str, ok: bool) -> None:
    """Print PASS/FAIL for one check and count failures."""
    global fails
    fails += not ok
    print("PASS" if ok else "FAIL", name)


now = dt.datetime(2026, 12, 10, 12, 0)
picked = pe.pick(ROWS, {}, now, 30)
check("pick: only food, never the park", all(r["k"] == "restaurant" for r in picked))
check("pick: not chains first", [r["chain"] for r in picked] == sorted(r["chain"] for r in picked))

check("no key: exit 0, nothing written", pe.main(["vegas"]) == 0 and not CACHE.exists())
check("dry: writes nothing", pe.main(["vegas", "--dry"]) == 0 and not CACHE.exists())

pe.main(["vegas", "--fake"])
c = json.loads(CACHE.read_text())
check("run 1 spends 30", c["meta"]["used"] == 30 and len(c["places"]) == 30)
check("cache is private (600)", (CACHE.stat().st_mode & 0o777) == 0o600)
pub = json.loads(PUB.read_text())
check("public file has no place ids and no misses",
      all(set(v) <= {"pl", "r", "rc"} for v in pub["places"].values())
      and len(pub["places"]) == sum("miss" not in e for e in c["places"].values()))
pe.main(["vegas", "--fake"])
check("same-day rerun spends nothing more", json.loads(CACHE.read_text())["meta"]["used"] == 30)
pe.main(["vegas", "--fake", "--limit", "500"])
check("--limit cannot pass DAY_CAP", json.loads(CACHE.read_text())["meta"]["used"] == pe.DAY_CAP)

old = {"pid": "p1", "pl": 2, "r": 4.5, "rc": 10, "t": "2026-11-01T00:00:00"}
places = {"a": dict(old), "b": dict(old, t="2026-12-01T00:00:00")}
check("expire: drops 30+ day data, keeps pid", pe.expire(places, now) == 1 and places["a"] == {"pid": "p1"}
      and places["b"]["r"] == 4.5)

e = {}
row = {"n": "X", "lat": 36.1, "lon": -115.1}
check("far match is a miss", pe.store(e, row, {"id": "q", "location": {"latitude": 36.11, "longitude": -115.1}}, now)
      == "far" and "pid" not in e[pe.key_of(row)])
check("near match stores price as 0-4", pe.store(e, row, {"id": "q", "priceLevel": "PRICE_LEVEL_EXPENSIVE",
      "location": {"latitude": 36.1005, "longitude": -115.1}}, now) == "hit" and e[pe.key_of(row)]["pl"] == 3)

CACHE.write_text("{broken")
pe.main(["vegas", "--fake"])
check("bad cache kept as .bad, run continues", (TMP / "data/places_cache-vegas.json.bad").exists() and CACHE.exists())


def boom(*_a):
    """Stand-in for Google answering 429."""
    raise pe.Stop("HTTP 429")


USAGE = TMP / "data/usage.json"
USAGE.write_text(json.dumps({"month": dt.date.today().isoformat()[:7], "used": pe.MONTH_CAP - 4}))
CACHE.unlink()
pe.main(["vegas", "--fake"])
check("shared month cap: only 4 left -> asks 4",
      json.loads(CACHE.read_text())["meta"]["used"] == 4 and json.loads(USAGE.read_text())["used"] == pe.MONTH_CAP)
USAGE.write_text("{}")

pe.ask_fake, real = boom, pe.ask_fake
CACHE.unlink()
pe.main(["vegas", "--fake"])
check("429 stops the run, file still written", json.loads(CACHE.read_text())["meta"]["used"] == 0)
pe.ask_fake = real

print(f"{fails} failed")
sys.exit(1 if fails else 0)
