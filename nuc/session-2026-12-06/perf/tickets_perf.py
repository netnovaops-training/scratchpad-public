#!/usr/bin/env python3
"""tickets_perf.py - speed badge for tickets: Chrome Lighthouse scores of the page a ticket's Address points at.

Jason 2026-12-07: "every page to have a dev page run on it ... the one Chrome uses so you can get metrics and put the
badge on my tickets". Lighthouse IS what Chrome DevTools runs (its Lighthouse panel); lh_collect.py runs it on every
page group named in ticket Addresses and writes ~/ticket-stats/lighthouse.json. This module only reads that file.

Like the shield and bolt (tickets_v2), the badge is computed when shown, never written into a ticket, so it cannot
go stale: re-run lh_collect.py and every ticket on that page shows the new score.

  rocket colour: performance >= 90 green, 50-89 orange, < 50 red (Lighthouse's own bands); none = page not measured.

Measured SIGNED OUT (the runner has no household sign-in): for pages behind sign-in the score is what a visitor's
browser loads first (redirect + sign-in page), and the badge says so. Kept out of tickets_v2.py (553 lines).
"""
import json
import pathlib

DATA = pathlib.Path.home() / "ticket-stats" / "lighthouse.json"
BAND = ((90, "🟢"), (50, "🟠"), (0, "🔴"))

# Address site level (second " > " part of 'example.com > ...') -> page key in lighthouse.json.
# A third level that names its own page (e.g. '> /mom') wins when that page was measured.
SITE_KEY = {
    "/ (home)": "home", "sign-in (auth)": "signin", "todo (tickets)": "todo", "drop (Novashare)": "drop",
    "media": "media", "msdee (Mom)": "msdee", "abyss": "abyss", "tandoor": "tandoor", "cloud": "cloud",
    "homebox": "homebox", "studio": "studio", "dj": "dj",
}
SUB_KEY = {"/mom": "mom"}

_cache = {"mtime": None, "data": None}


def load():
    """lighthouse.json as a dict ({} when it has not been collected yet). Re-read only when the file changes."""
    try:
        m = DATA.stat().st_mtime
    except OSError:
        return {}
    if _cache["mtime"] != m:
        try:
            _cache["data"] = json.loads(DATA.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _cache["data"] = {}
        _cache["mtime"] = m
    return _cache["data"] or {}


def page_key(address):
    """'example.com > msdee (Mom) > /mom' -> 'mom'; None when the address is not a measured web page."""
    parts = [p.strip() for p in (address or "").split(" > ")]
    if len(parts) < 2 or parts[0] != "example.com":
        return None
    if len(parts) > 2 and parts[2] in SUB_KEY:
        return SUB_KEY[parts[2]]
    return SITE_KEY.get(parts[1])


def perf(t):
    """The measured page for one parsed ticket: {key, url, perf, a11y, bp, seo, lcp_ms, tbt_ms, cls, ...} or None."""
    key = page_key(t["fields"].get("Address", ""))
    d = load()
    p = (d.get("pages") or {}).get(key) if key else None
    if not p or p.get("perf") is None:
        return None
    return dict(p, key=key, measured=d.get("measured", ""))


def colour(score):
    """Lighthouse band colour for a 0-100 score."""
    return next(c for floor, c in BAND if score >= floor)


def badge(t):
    """'🚀🟢93' / '🚀🔴41', or '' when the ticket's page was not measured."""
    p = perf(t)
    return f"🚀{colour(p['perf'])}{p['perf']}" if p else ""
