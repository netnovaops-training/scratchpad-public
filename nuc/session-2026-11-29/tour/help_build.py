#!/usr/bin/env python3
"""help_build.py <city> -- build tour/<city>/help.json (food pantries, county DSS, housing, HEAP, online help).

2026-11-29 (T1106). Reads help_curated_<city>.json beside this script: every entry was checked by web search on
2026-11-29 and carries "confirm": true where listings disagree (address, phone or hours). An entry past its
verify_by date leaves the page and goes to help_review_<city>.txt for Jason. Addresses are geocoded once with
Nominatim (cache shared with support_meetings.py). Hours are weekly rules; the page works out open / closing /
closed from them and the visitor's travel time, on the phone.
Cron: weekly with support_meetings.py.
"""
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import support_meetings as sm  # noqa: E402  geocode() + its cache


def main():
    city = sys.argv[1]
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.home() / f"nuc-homelab/web/public/tour/{city}/help.json"
    now = dt.datetime.now(dt.timezone.utc)
    items = json.loads((HERE / f"help_curated_{city}.json").read_text(encoding="utf-8"))
    cache = json.loads(sm.GEOCACHE.read_text(encoding="utf-8")) if sm.GEOCACHE.exists() else {}
    keep, stale = [], []
    for it in items:
        vb = dt.datetime.fromisoformat(it["verify_by"]).replace(tzinfo=dt.timezone.utc)
        if it.get("address") and it.get("lat") is None:
            ll = sm.geocode(it["address"], cache)
            if ll:
                it["lat"], it["lon"] = ll
        (keep if vb > now else stale).append({**it, "valid_until": vb.isoformat()})
    sm.GEOCACHE.write_text(json.dumps(cache, indent=0), encoding="utf-8")
    data = {"built": now.replace(microsecond=0).isoformat(), "city": city, "items": keep}
    fd, tmp = tempfile.mkstemp(dir=out.parent, prefix=".help-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.chmod(tmp, 0o644)
    os.replace(tmp, out)
    (HERE / f"help_review_{city}.txt").write_text("".join(f"{s['verify_by']}  {s['name']}  {s['url']}\n" for s in stale), encoding="utf-8")
    print(f"wrote {out}: {len(keep)} items, {sum('lat' in k for k in keep)} with pins, {len(stale)} need review")


if __name__ == "__main__":
    main()
