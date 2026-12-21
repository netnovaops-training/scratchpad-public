#!/usr/bin/env python3
"""/home v2: one card file per person, the card contract the new /home page reads (2026-11-24, sandbox).

Jason's brief (2026-11-24): "make the home page much nicer, go deeper with the cards ... more content and
context-aware cards ... each person has their own page; the theme comes from the context of what's on the page
and the person's profile. I wanted Homer but not that in depth."

Writes ~/nuc-homelab/web/public/wall/me/<email>.json once a minute (called from wall_snapshot.py, after
home_cards.write_all). Caddy serves it as /home/me.json by rewriting to the file named by X-Auth-Email (the
header forward_auth sets and a browser cannot forge); /home/me/* itself is refused, like /home/cards/*.
A SEPARATE folder from cards/ on purpose: home_cards.write_all deletes every *.json in cards/ it did not write.

THE CARD CONTRACT (keep it simple; the Hardware card from the other job uses the same shape):
  {"v": 2, "at": unix, "who": "first name", "role": "owner|family|guest", "theme": "horizon|grove|harbor",
   "layout": "space|classic", "seed"?: 64 hex (only when the server key is set),
   "alert": {"level": 0|1|2|null, "text": "..."}   (owner only)
   "cards": [card, ...]}                             (already in importance order for this person)
  card = {"id", "kind", "title", "status": "ok|warn|bad|unknown|soon", "accent": "#rrggbb",
          "items": [{"label", "value"?, "unit"?, "detail"?, "href"?, "status"?}], "updated": unix|null,
          optional: "href", "line", "shelf", "icon", "theme_hint", "size": "wide|tall",
          "page" (link to a preview page, T1005 "smart cards", not built yet), "actions": [{"label", "href"}]}
  A missing number is null (the page shows "—"), never a fake 0.

Rules: read-only sources only; every source has a short timeout and a failure becomes null (logged once per
change by wall_snapshot.note); no email address ever lands in a file (scrub() replaces any that slips in);
nobody sees another person's cards (one file per person, picked by Caddy). Nothing here comes from a viewer.

Sources: the snapshot wall_snapshot.py already took (Prometheus machines, Kuma "family" status page); short
server-side probes of each app's upstream (gateway.py's idea: 3 s, run together, never raise); Open-Meteo
(no key; place from the weather-validation config); Abyss counts file (counts only, owner only; Abyss does not write it yet);
TODO-ALL.md (owner only). Photos are a placeholder ("soon") until a source exists.

v2.1 (2026-11-24, Jason's phone review):
  - METRICS (machines, fans, disks, bandwidth, latency) carry "zone": "metrics" and the page draws them at the BOTTOM.
    Only the owner and the people in CONFIG's "metrics_grants" list get them; nobody else's file has a number.
  - Bandwidth comes from net.json (wall_net5.py, 5 s, the machines' real NICs). Prometheus' NUC number is the
    node-exporter container's own bridge traffic (a few hundred b/s), so it is only the fallback.
  - Latency: ping RTT from the NUC to the PC, Pi and NAS over Tailscale, once a minute (3 pings, 1 s cap each).
  - "city": {"live"} for everyone (Owncast's public /api/status: is the DJ on air), plus "bps" (all machines'
    traffic) for metric viewers. The page's skyline dances to it.
  - Novashare "Waiting for you": transfers in state 'ready' (not expired) with a wrap for this person, counted from
    the relay's devices.db, opened read-only (mode=ro). Person ids from drop.toml's [[person]] emails.
  - Fans: a fan that fails, or reads 0 while it should spin, gets "crash": true (the page draws a meteor).
  - Calendar: owner and family get a "Connect your calendar" card; the ICS link stays in their own browser and
    goes only to the stateless /home/cal/ proxy (home_cal.py). Nothing about it is stored here.
v2.2 (2026-11-24, the items v2.1 left undone):
  - Weather where you are: the day card carries "endpoint": "wx"; the page asks /home/wx (home_cal.py + home_geo.py,
    DB-IP Lite) for the visitor's city and falls back to this card (home) when it says nothing.
  - "notes" card: the person's open notes (titles, newest first) and the profile they filled in (prefs.json goal,
    interests, hobbies) from ~/documents/<their page>/, read-only. No card when they filled nothing in.
  - "shelf" card: newest books in the person's own Kavita library (Kavita's own bind mounts, read from docker
    inspect: ~/documents/<page> or ~/manga/<page>), else the shared shelves' newest. File names only, read-only;
    only for people with the Reader grant.
  - "photos" card for everyone: a placeholder until the Gallery job (SFW only).
  - App context lines ("ctx", T1005 part 1): shared, non-personal lines from each app, cached 10 min. Tokens come
    only from names referenced in ~/nuc-homelab/secrets.refs (environment at run time); a missing one = no line.
  - Themes per person: CONFIG "themes": {email: theme}; default by role (owner horizon, family grove, guest harbor).
space layout (2026-11-24, LIVE for Jason the same day; Jason: "Make it live. The space page."):
  - "layout": "space" | "classic" per person from CONFIG "layouts": {email: layout}; missing or unknown = "classic".
    A layout that names a scene sends the person to wall/scenes/<layout>/ (space: their pages as planets of their own
    solar system). Adding a scene = its folder + its name in SCENES here and in wall/home.js.
  - "seed": HMAC-SHA256(server key, per-person random id), 64 hex. The key is HOME_SEED_KEY from the environment
    (wall_ensure.sh runs this under `pass run --env-file home-cards/home.refs`; the value lives only in Proton Pass).
    The random id is made once per person (secrets.token_hex(16)) and kept in home-cards/seed_ids.json (0600,
    outside wall/, never served). The email never goes into the seed. No key = no "seed" and no ids file is touched
    (the page then shows the list view). Same seed every minute and every device; two people never share one.
  python3 home_v2.py --dry-run OUTDIR   one pass with real data into OUTDIR (sandbox), then exit
"""
import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import time
import tomllib
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import home_cards  # CATALOG, can_use(): the same grants as today's tiles

WALL = Path.home() / "nuc-homelab/web/public/wall"
OUT = WALL / "me"
TODO = Path.home() / "nuc-homelab/TODO-ALL.md"
WEATHER_CFG = Path.home() / "weather-validation-src/weather-validation/config.toml"
ABYSS_COUNTS = Path.home() / "alerts/abyss-in/abyss-counts.json"  # written by Abyss (not yet)
HARDWARE_CARD = Path.home() / "nuc-homelab/home-cards/hardware.card.json"  # the other job's card (outside wall/: not served)
# 2026-12-08: LAN addresses here went stale (PC firewall T1115 = Tailscale only; jellyfin/drop/paperless bound to
# 127.0.0.1; n8n is on the Pi) and every card said "Not answering" while up. Now Tailscale / loopback; checked live.
PC = ("tcp", "100.64.0.13", 443)             # apps served through SuperNova's Caddy: "its door answers"
NUC_WEB = ("tcp", "127.0.0.1", 8543)          # static pages Caddy serves itself
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# v2.1 sources (2026-11-24)
CONFIG = Path.home() / "nuc-homelab/home-cards/home_v2.json"   # {"metrics_grants": [email, ...]}; outside wall/, never served
NET5 = WALL / "net.json"                                         # wall_net5.py, every 5 s
OWNCAST = "http://127.0.0.1:8095/api/status"                     # the DJ stream's public status (same as dj.<domain>/api/status)
NOVA_DB = Path.home() / "intake-unsorted/.atomic-staging/devices.db"   # Novashare relay (intake /srv/unsorted)
DROP_TOML = Path.home() / ".config/drop/drop.toml"               # Novashare people: email -> person id
TAILNET = [("supernova", "SuperNova", "100.64.0.13"), ("pi", "Pi", "100.64.0.11"), ("nas", "NAS", "100.64.0.12")]
METRIC_KINDS = {"machine", "fans", "hardware", "latency"}
# v2.2 sources (2026-11-24)
DOCS = Path.home() / "documents"                                 # notes_api.py's per-person folders
MANGA = Path.home() / "manga"
SECRET_REFS = Path.home() / "nuc-homelab/.env"  # 2026-12-07: was secrets.refs (merged into the one .env)          # NAMES only are read here, never values
THEMES = ("horizon", "grove", "harbor", "aurora", "ember")       # = home.css [data-theme]; same tokens and motion
ROLE_THEME = {"owner": "horizon", "family": "grove", "guest": "harbor"}
BOOKS = {".pdf", ".epub", ".cbz", ".cbr", ".cb7", ".zip", ".rar", ".7z", ".mobi", ".azw3"}
SHELF_N, WALK_MAX = 5, 20000
# space layout (2026-11-24)
SCENES = ("space",)        # = wall/scenes/<name>/ and SCENES in wall/home.js; jungle, beach, sunset come later
LAYOUTS = SCENES + ("classic",)
SEED_IDS = Path.home() / "nuc-homelab/home-cards/seed_ids.json"  # {email: random id}; 0600, outside wall/, never served
SEED_KEY_ENV = "HOME_SEED_KEY"                                   # the HMAC key; environment only (pass run), never a file

# href (or href prefix) -> how to tell it is up. ("http", url): any answer below 500 is up (a 403 from an app
# that wants its sign-in header still proves it runs). ("tcp", host, port): the port accepts. ("kuma", name):
# Uptime Kuma's verdict from the snapshot. Probed 2026-11-24 from the NUC: every entry below answered.
CHECKS = {
    "/library/": ("http", "http://127.0.0.1:8781/"), "/garden/": ("http", "http://127.0.0.1:8781/"),
    # 12-08: /recipe/ was ("kuma", "Tandoor"): that monitor checks an old duckdns name (ENOTFOUND); Tandoor is behind the PC Caddy.
    "/us/": NUC_WEB, "/read/": ("http", "http://127.0.0.1:8089/"), "/listen": PC,
    "/recipe/": PC, "/tickets/": ("http", "http://127.0.0.1:8788/"),
    "/money": ("http", "http://127.0.0.1:5006/"), "/receipts/": ("http", "http://127.0.0.1:8786/"),
    "https://homebox.": ("http", "http://127.0.0.1:8090/"), "/paperless/": ("http", "http://127.0.0.1:8000/"),
    "/pdf/": ("http", "http://127.0.0.1:8083/"), "/tools/": ("http", "http://127.0.0.1:8082/"),
    "/git/": ("http", "http://127.0.0.1:3000/"), "/portainer/": PC,
    # "https://peewee.": ("kuma", "The First Voice"),   # 12-08: site offline since 12-02 (Jason: "Put peewee down"); back: uncomment here + home_cards
    # "https://studio.": ("kuma", "Pee-Wee Studio"),   # 2026-11-24: Studio taken offline by Jason (Caddy 503);
    #                                                   # back: uncomment here and its line in home_cards.CATALOG
    "/jason/android": PC, "/engine": PC, "/grafana/": ("http", "http://127.0.0.1:3003/"),
    "https://abyss.": ("http", "http://127.0.0.1:8300/healthz"), "https://drop.": ("http", "http://127.0.0.1:8100/"),
    "https://media.": ("http", "http://127.0.0.1:8096/"), "https://n8n.": ("http", "http://100.64.0.11:5678/"),
    "/jason/": PC, "/adam/": ("http", "http://127.0.0.1:8781/"), "/chris/": ("http", "http://127.0.0.1:8781/"),
    "/cody/": ("http", "http://127.0.0.1:8781/"), "/danilo/": ("http", "http://127.0.0.1:8781/"),
    "/robin/": ("http", "http://127.0.0.1:8781/"), "/mom/": ("http", "http://127.0.0.1:8781/"),
    "/casey/": ("http", "http://127.0.0.1:8781/"),
}
# Owner-only apps that are not in home_cards.CATALOG (subdomains Jason uses daily).
OWNER_APPS = [
    ("Projects", "Abyss", "One-time, view-only links that burn after opening.", "https://abyss.example.com/", "#ff8a3d"),
    ("Projects", "Novashare", "Send a file anywhere: it lands in the right app.", "https://drop.example.com/", "#b388ff"),
    ("Family & house", "Media", "Films and shows on Jellyfin.", "https://media.example.com/", "#ff6b6b"),
    ("Administrative", "Automations", "n8n flows that run the house's chores.", "https://n8n.example.com/", "#ff9e6b"),
]
# name -> (icon id in the page's sprite, theme_hint for the card skin)
LOOK = {
    "Your page": ("home", "warm"), "Library": ("book", "paper"), "Garden Library": ("leaf", "garden"),
    "For each other": ("heart", "warm"), "Reader": ("reader", "paper"), "Listen": ("headphones", "cinema"),
    "Recipes": ("pot", "kitchen"), "To-do": ("check", "focus"), "Money": ("wallet", "finance"),
    "Receipts": ("receipt", "finance"), "Warranties": ("shield", "paper"), "Documents": ("doc", "paper"),
    "PDF tools": ("pdf", "tool"), "Utilities": ("wrench", "tool"), "Code": ("code", "code"),
    "Containers": ("box", "code"), "The First Voice": ("radio", "cinema"), "Pee-Wee Studio": ("mic", "cinema"),
    "Android": ("phone", "code"), "Engine Bay": ("gauge", "health"), "Log history": ("logs", "code"),
    "Abyss": ("eye", "void"), "Novashare": ("share", "focus"), "Media": ("film", "cinema"),
    "Automations": ("flow", "tool"),
}
# Better words than the catalog's for a few tiles (Garden for All: the old name is retired, 2026-11).
LINE = {"Garden Library": "Garden for All: guides, handbooks and catalogues."}
WMO = {0: ("Clear", "sun"), 1: ("Mostly clear", "sun"), 2: ("Partly cloudy", "cloud-sun"), 3: ("Overcast", "cloud"),
       45: ("Fog", "fog"), 48: ("Freezing fog", "fog"), 51: ("Light drizzle", "rain"), 53: ("Drizzle", "rain"),
       55: ("Heavy drizzle", "rain"), 56: ("Freezing drizzle", "rain"), 57: ("Freezing drizzle", "rain"),
       61: ("Light rain", "rain"), 63: ("Rain", "rain"), 65: ("Heavy rain", "rain"), 66: ("Freezing rain", "rain"),
       67: ("Freezing rain", "rain"), 71: ("Light snow", "snow"), 73: ("Snow", "snow"), 75: ("Heavy snow", "snow"),
       77: ("Snow grains", "snow"), 80: ("Showers", "rain"), 81: ("Showers", "rain"), 82: ("Heavy showers", "rain"),
       85: ("Snow showers", "snow"), 86: ("Snow showers", "snow"), 95: ("Thunderstorm", "storm"),
       96: ("Thunderstorm, hail", "storm"), 99: ("Thunderstorm, hail", "storm")}
_cache = {}   # name -> (expires_at, value): weather every 15 min, probes every minute


def scrub(x):
    """Replace anything that looks like an email address, anywhere in the structure."""
    if isinstance(x, str):
        return EMAIL.sub("[hidden]", x)
    if isinstance(x, list):
        return [scrub(v) for v in x]
    if isinstance(x, dict):
        return {k: scrub(v) for k, v in x.items()}
    return x


def cached(name, ttl, fn):
    hit = _cache.get(name)
    if hit and hit[0] > time.time():
        return hit[1]
    try:
        val = fn()
    except Exception:  # noqa: BLE001 - any failure is "no data", shown as a dash
        val = None
    _cache[name] = (time.time() + (ttl if val is not None else 60), val)
    return val


def check_for(href):
    best = ""
    for k in CHECKS:
        if href.startswith(k) and len(k) > len(best):
            best = k
    return CHECKS.get(best)


def probe(spec, kuma):
    """-> (status, detail). Never raises; 3 s cap per check."""
    if spec is None:
        return "unknown", "No check for this page yet"
    t0 = time.monotonic()
    try:
        if spec[0] == "kuma":
            row = next((u for u in (kuma or []) if u.get("name") == spec[1]), None)
            if not row or row.get("up") is None:
                return "unknown", "No reading from the uptime monitor"
            day = row.get("day")
            tail = f", {day:g}% of the last day" if isinstance(day, (int, float)) else ""
            return ("ok", "Online" + tail) if row["up"] else ("bad", "Down" + tail)
        if spec[0] == "tcp":
            with socket.create_connection((spec[1], spec[2]), timeout=3):
                pass
        else:
            req = urllib.request.Request(spec[1], method="GET", headers={"User-Agent": "home-v2-probe"})
            try:
                urllib.request.urlopen(req, timeout=3).close()
            except urllib.error.HTTPError as e:
                if e.code >= 500:
                    return "bad", f"Answers with an error ({e.code})"
        ms = int((time.monotonic() - t0) * 1000)
        return ("warn", f"Slow to answer ({ms} ms)") if ms > 1500 else ("ok", f"Online, {ms} ms")
    except Exception:  # noqa: BLE001
        return "bad", "Not answering"


def home_place():
    """(lat, lon, tz, place) of home: the place the weather-validation project already scores forecasts for."""
    lat, lon, tz, place = 42.8496, -73.8020, "America/New_York", "Clifton Park"
    try:
        cfg = tomllib.loads(WEATHER_CFG.read_text())

        def find(d):
            if isinstance(d, dict):
                if "lat" in d and "lon" in d:
                    return d
                for v in d.values():
                    r = find(v)
                    if r:
                        return r
            if isinstance(d, list):
                for v in d:
                    r = find(v)
                    if r:
                        return r
            return None
        loc = find(cfg)
        if loc:
            lat, lon = float(loc["lat"]), float(loc["lon"])
            tz = loc.get("timezone", tz)
            place = str(loc.get("name", place)).replace("_", " ").title().split(" (")[0]
    except (OSError, ValueError, KeyError):
        pass
    return lat, lon, tz, place


def forecast(lat, lon, tz, place, us=True):
    """Open-Meteo (no key) for one place -> the day card's weather dict. v2.2: also used by home_cal.py's /wx for the
    visitor's own city (tz "auto": the hours come back in that city's local time). us=False: Celsius and km/h."""
    q = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon, "timezone": tz, "forecast_days": 1,
        "temperature_unit": "fahrenheit" if us else "celsius", "wind_speed_unit": "mph" if us else "kmh",
        "precipitation_unit": "inch" if us else "mm",
        "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m,is_day",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset",
        "hourly": "temperature_2m,weather_code,precipitation_probability"})
    d = json.loads(urllib.request.urlopen(f"https://api.open-meteo.com/v1/forecast?{q}", timeout=5).read())
    cur, day, hr = d["current"], d["daily"], d["hourly"]
    now_h = cur["time"][:13]
    start = next((i for i, t in enumerate(hr["time"]) if t[:13] >= now_h), 0)
    hours = [{"t": hr["time"][i][11:16], "temp": round(hr["temperature_2m"][i]),
              "icon": WMO.get(hr["weather_code"][i], ("", "cloud"))[1], "rain": hr["precipitation_probability"][i]}
             for i in range(start + 1, min(start + 7, len(hr["time"])))]
    word, icon = WMO.get(cur["weather_code"], ("—", "cloud"))
    if icon == "sun" and not cur.get("is_day", 1):
        icon = "moon"
    return {"place": place, "temp": round(cur["temperature_2m"]), "feels": round(cur["apparent_temperature"]),
            "word": word, "icon": icon, "wind": round(cur["wind_speed_10m"]), "wind_unit": "mph" if us else "km/h",
            "hi": round(day["temperature_2m_max"][0]), "lo": round(day["temperature_2m_min"][0]),
            "rain": day["precipitation_probability_max"][0],
            "sunrise": day["sunrise"][0][11:16], "sunset": day["sunset"][0][11:16], "hours": hours}


def weather():
    lat, lon, tz, place = home_place()
    return forecast(lat, lon, tz, place)


def abyss_counts():
    """Owner only: how many links wait, and how many opened or burned in the last day. Counts, nothing else.
    Tried 2026-11-24: Abyss's /api/items on loopback answers 403 without Caddy's proxy secret (audit 8), and this
    job must not hold that secret. So Abyss has to publish the counts itself: ABYSS_COUNTS, a small JSON file
    {"waiting": n, "opened_24h": n, "burned_24h": n, "at": unix} in its mounted alerts folder. Until it does: null."""
    d = json.loads(ABYSS_COUNTS.read_text())
    if time.time() - float(d.get("at", 0)) > 900:   # stale counts are worse than a dash
        return None
    return {"waiting": int(d["waiting"]), "opened": int(d["opened_24h"]), "burned": int(d["burned_24h"])}


def theme_choices():
    """v2.2: CONFIG "themes": {email: theme} (one of THEMES). Missing, broken or unknown = the role's default."""
    try:
        d = json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    t = d.get("themes") if isinstance(d, dict) else None
    return {e.strip().lower(): v for e, v in (t or {}).items()
            if isinstance(e, str) and "@" in e and v in THEMES} if isinstance(t, dict) else {}


def metrics_grants():
    """Emails (lower case) Jason granted the metrics to. Missing or broken file = nobody but the owner."""
    try:
        d = json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {e.strip().lower() for e in (d.get("metrics_grants") or []) if isinstance(e, str) and "@" in e}


def layout_choices():
    """CONFIG "layouts": {email: "space"|"classic"}. Missing, broken or unknown = classic (the v2.2 card page)."""
    try:
        d = json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    t = d.get("layouts") if isinstance(d, dict) else None
    return {e.strip().lower(): v for e, v in (t or {}).items()
            if isinstance(e, str) and "@" in e and v in LAYOUTS} if isinstance(t, dict) else {}


def seed_ids(emails):
    """{email: random id} for everyone in emails; new people get a fresh id and the file is rewritten (0600, atomic).
    A broken file is NOT overwritten (that would give everyone a new system): returns {} and the caller writes no seed."""
    import secrets
    try:
        ids = json.loads(SEED_IDS.read_text(encoding="utf-8")) if SEED_IDS.exists() else {}
    except (OSError, ValueError):
        return {}
    if not isinstance(ids, dict):
        return {}
    new = [e for e in emails if not (isinstance(ids.get(e), str) and re.fullmatch(r"[0-9a-f]{32}", ids[e]))]
    if new:
        for e in new:
            ids[e] = secrets.token_hex(16)
        tmp = SEED_IDS.with_name("." + SEED_IDS.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(ids, f, indent=1, sort_keys=True)
        os.replace(tmp, SEED_IDS)
    return ids


def seed_of(key, pid):
    """HMAC-SHA256(key, random id) as 64 hex: deterministic per person, unguessable without the key."""
    import hashlib
    import hmac
    return hmac.new(key.encode(), pid.encode(), hashlib.sha256).hexdigest()


def owncast_live():
    """True while the DJ is on air (Owncast's public status; 2 s cap)."""
    return bool(json.loads(urllib.request.urlopen(OWNCAST, timeout=2).read()).get("online"))


def net_now(snap):
    """machine id -> (down, up) in bits/s. net.json when it is under a minute old (real NICs), else the snapshot."""
    out = {m.get("id"): (m.get("down"), m.get("upl")) for m in (snap or {}).get("machines") or []}
    try:
        d = json.loads(NET5.read_text())
        if time.time() - float(d.get("at", 0)) < 60:
            for k, v in (d.get("machines") or {}).items():
                out[k] = (v.get("down"), v.get("upl"))
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return out


def ping_ms(ip):
    """-> (min, avg) RTT in ms over 3 pings, or None when nothing answered. Tried 2026-11-24 from the NUC:
    PC 0.9, Pi 0.9, NAS 10.9 ms avg (NAS min 0.9: its Tailscale path jitters, so the status uses the min)."""
    try:
        r = subprocess.run(["ping", "-c", "3", "-i", "0.2", "-W", "1", "-q", ip], capture_output=True, text=True, timeout=6)
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"= ([\d.]+)/([\d.]+)/", r.stdout)
    return (float(m.group(1)), float(m.group(2))) if m else None


def latency():
    with ThreadPoolExecutor(max_workers=3) as ex:
        return dict(zip((t[0] for t in TAILNET), ex.map(lambda t: ping_ms(t[2]), TAILNET)))


def latency_card(lat, now):
    """One slim row: NUC to each machine. Amber from 20 ms at the best of 3 (a relayed, not direct, Tailscale path)."""
    items = []
    for mid, name, _ in TAILNET:
        v = (lat or {}).get(mid)
        if lat is None:
            st, word = "unknown", "not measured"
        elif v is None:
            st, word = "bad", "no answer"
        else:
            st, word = ("warn", "slow path") if v[0] >= 20 else ("ok", "direct")
        items.append({"label": name, "value": None if not v else round(v[1], 1), "unit": "ms", "status": st, "word": word})
    status = worst(*(i["status"] for i in items))
    return {"id": "latency", "kind": "latency", "title": "Latency", "icon": "flow", "theme_hint": "health",
            "zone": "metrics", "size": "wide", "status": status,
            "accent": {"ok": "#5fd3a6", "warn": "#f2b441", "bad": "#ff5d7a"}.get(status, "#8f86a8"),
            "line": "Round trip from the NUC over Tailscale, measured every minute.", "items": items,
            "updated": now if lat is not None else None}


def nova_people():
    """email -> Novashare person id, from drop.toml (the same table the relay uses)."""
    d = tomllib.loads(DROP_TOML.read_text(encoding="utf-8"))
    return {e.strip().lower(): p.get("id") for p in d.get("person") or [] for e in p.get("emails") or []
            if isinstance(e, str) and p.get("id")}


def nova_waiting():
    """person id -> transfers waiting (state 'ready', not expired, with a wrap for one of their devices).
    Read-only (mode=ro). No relay table yet = nothing was ever sent = {}. No database = None (a dash)."""
    if not NOVA_DB.exists():
        return None
    c = sqlite3.connect(f"file:{NOVA_DB}?mode=ro", uri=True, timeout=2)
    try:
        if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='transfer'").fetchone():
            return {}
        rows = c.execute("SELECT w.person, count(DISTINCT t.id) FROM transfer t JOIN wrap w ON w.transfer_id = t.id"
                         " WHERE t.state = 'ready' AND t.expires_at > ? GROUP BY w.person", (int(time.time()),)).fetchall()
    finally:
        c.close()
    return {p: n for p, n in rows}


def page_slug(email, landing):
    """The person's own page ("/casey/" -> "casey") from landing.json, or None."""
    m = re.fullmatch(r"/([a-z0-9][a-z0-9-]{0,30})/", (landing or {}).get(email) or "")
    return m.group(1) if m else None


def notes_info(slug):
    """Open notes (title, updated) newest first + the profile the person filled in. None when there is nothing.
    Read-only: the first line of each note is notes_api.py's JSON header; the body is never read."""
    base = DOCS / slug
    notes = []
    for f in sorted((base / "inbox/open").glob("*.md"))[:200]:
        try:
            with f.open(encoding="utf-8", errors="replace") as fh:
                head = json.loads(fh.readline())
        except (OSError, ValueError):
            continue
        if not isinstance(head, dict):
            continue
        t = str(head.get("title") or "").strip() or "Untitled note"
        notes.append({"title": t if len(t) <= 80 else t[:79].rstrip() + "…", "updated": str(head.get("updated") or "")})
    notes.sort(key=lambda n: n["updated"], reverse=True)
    prof = []
    try:
        pr = json.loads((base / "prefs.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pr = {}
    if isinstance(pr, dict):
        if isinstance(pr.get("goal"), str) and pr["goal"].strip():
            prof.append({"label": "Goal", "value": pr["goal"].strip()[:140]})
        for k, lab in (("interests", "Interests"), ("hobbies", "Hobbies")):
            v = [str(x).strip() for x in pr.get(k) or [] if str(x).strip()] if isinstance(pr.get(k), list) else []
            if v:
                prof.append({"label": lab, "value": ", ".join(v[:6])[:140]})
    if not notes and not prof:
        return None
    return {"n": len(notes), "notes": notes[:3], "profile": prof}


def kavita_roots():
    """Kavita's library folders, from its own bind mounts (docker inspect, read-only): {"people": {slug: [paths]},
    "shared": [paths]}. A mount whose source is ~/documents/<x> or ~/manga/<x> is x's own shelf; anything else is
    shared. Checked 2026-11-24: jason and alex (documents), casey (manga), three /mnt/vault/drive folders (shared)."""
    out = subprocess.run(["docker", "inspect", "kavita", "--format",
                          "{{range .Mounts}}{{.Source}}\t{{.Destination}}\n{{end}}"],
                         capture_output=True, text=True, timeout=10, check=True).stdout
    people, shared = {}, []
    for line in out.splitlines():
        src, _, dst = line.partition("\t")
        if not dst.startswith(("/books", "/manga", "/comics")):
            continue                                   # /kavita/config is not a shelf
        sp = Path(src)
        if sp.parent in (DOCS, MANGA):
            people.setdefault(sp.name, []).append(sp)
        else:
            shared.append(sp)
    return {"people": people, "shared": shared}


def newest_books(roots, n=SHELF_N):
    """Newest series in these folders: a top-level sub-folder is a series (Kavita's rule), a loose file is its own.
    Walks at most WALK_MAX entries, 4 levels; dot-folders skipped. -> [{"title", "at"}]."""
    best, seen = {}, 0
    for root in roots:
        stack = [(str(root), None, 0)]
        while stack and seen < WALK_MAX:
            d, series, depth = stack.pop()
            try:
                entries = list(os.scandir(d))
            except OSError:
                continue
            for e in entries:
                seen += 1
                if e.name.startswith("."):
                    continue
                try:
                    if e.is_dir(follow_symlinks=False):
                        if depth < 4:
                            stack.append((e.path, series or e.name, depth + 1))
                    elif os.path.splitext(e.name)[1].lower() in BOOKS:
                        t = series or os.path.splitext(e.name)[0]
                        m = e.stat().st_mtime
                        if m > best.get(t, 0):
                            best[t] = m
                except OSError:
                    continue
    out = []
    for t, m in sorted(best.items(), key=lambda x: -x[1])[:n]:
        t = re.sub(r"\s+", " ", t.replace("_", " ")).strip(" -")
        out.append({"title": t if len(t) <= 70 else t[:69].rstrip() + "…", "at": int(m)})
    return out


def shelves():
    """{"people": {slug: [books]}, "shared": [books]} (the caller caches it 30 min)."""
    r = kavita_roots()
    return {"people": {k: newest_books(v) for k, v in r["people"].items()}, "shared": newest_books(r["shared"])}


# ---------- smart context lines on app cards (T1005 part 1, 2026-11-24) ----------
# Shared, non-personal lines only: none of these apps can be asked "for this person" with one house token.
# Each source names the token it needs. The token is read from the environment at run time, and only when its NAME
# is referenced in secrets.refs (pass:// references, injected by ~/bin/pass run). No name there = no line.
# Checked 2026-11-24: secrets.refs references none of these four names, so those lines stay off until Jason adds them.
# NOT VERIFIED against the live apps (no token to call them with); every answer is parsed defensively and any
# failure is "no line" (cached() turns an exception into None).
def _api(url, headers):
    req = urllib.request.Request(url, headers={"User-Agent": "home-v2-context", "Accept": "application/json", **headers})
    return json.loads(urllib.request.urlopen(req, timeout=4).read())


def _ctx_paperless(tok):
    d = _api("http://127.0.0.1:8000/api/documents/?is_in_inbox=true&page_size=1&fields=id",
             {"Authorization": "Token " + tok})
    n = int(d.get("count") or 0)
    return "Nothing waiting to sort" if not n else f"{n} document{'s' if n != 1 else ''} to sort"


def _ctx_jellyfin(tok):
    q = urllib.parse.urlencode({"SortBy": "DateCreated", "SortOrder": "Descending", "Limit": 1, "Recursive": "true",
                                "IncludeItemTypes": "Movie,Series"})
    d = _api(f"http://127.0.0.1:8096/Items?{q}", {"Authorization": f'MediaBrowser Token="{tok}"'})
    it = (d.get("Items") or [None])[0]
    return f"Latest added: {str(it.get('Name'))[:60]}" if isinstance(it, dict) and it.get("Name") else None


def _ctx_tandoor(tok):
    base = os.environ.get("TANDOOR_URL")        # Tandoor runs on the PC; its address comes with the token
    if not base:
        return None
    d = _api(f"{base.rstrip('/')}/api/recipe/?page_size=1", {"Authorization": "Bearer " + tok})
    n = int(d.get("count") or 0)
    return f"{n:,} recipes" if n else None


def _ctx_abs(tok):
    base = os.environ.get("ABS_URL")
    if not base:
        return None
    libs = _api(f"{base.rstrip('/')}/api/libraries", {"Authorization": "Bearer " + tok}).get("libraries") or []
    newest = None
    for lib in libs[:4]:
        d = _api(f"{base.rstrip('/')}/api/libraries/{urllib.parse.quote(str(lib.get('id')))}/items?sort=addedAt&desc=1&limit=1",
                 {"Authorization": "Bearer " + tok})
        for it in d.get("results") or []:
            md = (it.get("media") or {}).get("metadata") or {}
            if md.get("title") and (newest is None or (it.get("addedAt") or 0) > newest[0]):
                newest = (it.get("addedAt") or 0, md["title"])
    return f"Newest: {str(newest[1])[:60]}" if newest else None


CONTEXT = {"Documents": ("PAPERLESS_API_TOKEN", _ctx_paperless), "Media": ("JELLYFIN_API_KEY", _ctx_jellyfin),
           "Recipes": ("TANDOOR_API_TOKEN", _ctx_tandoor), "Listen": ("ABS_API_TOKEN", _ctx_abs)}


def secret_names():
    """The NAMES in secrets.refs (the part before the first space or =). Values are never read here."""
    names = set()
    for line in SECRET_REFS.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*[= ]", line)
        if m and not line.lstrip().startswith("#"):
            names.add(m.group(1))
    return names


def app_context(shelf):
    """app title -> one short, shared line. Reader's comes from the shelf (Kavita's own folders, no token)."""
    out = {}
    try:
        names = secret_names()
    except OSError:
        names = set()
    for title, (name, fn) in CONTEXT.items():
        tok = os.environ.get(name) if name in names else None
        if tok:
            v = cached("ctx-" + title, 600, lambda fn=fn, tok=tok: fn(tok))
            if v:
                out[title] = v
    if shelf and shelf.get("shared"):
        out["Reader"] = "Newest: " + shelf["shared"][0]["title"]
    return out


def missing_tokens():
    """For Jason: token names the context lines would use that secrets.refs does not reference (names only)."""
    try:
        names = secret_names()
    except OSError:
        names = set()
    return sorted(n for n, _ in CONTEXT.values() if n not in names)


def todo_summary():
    """Owner only: open count, P1 count, and the pinned [first] items (the work order), titles only."""
    open_n = p1 = 0
    first = []
    rx = re.compile(r"^- \[ \] \*\*(T\d+)\*\* ((?:\[[^\]]*\])*)\s*(.*)$")
    for line in TODO.read_text(encoding="utf-8", errors="replace").splitlines():
        m = rx.match(line)
        if not m:
            continue
        open_n += 1
        tags = m.group(2)
        p1 += "[P1]" in tags
        if "[first]" in tags and len(first) < 4:
            t = m.group(3).strip()
            first.append({"label": m.group(1), "detail": t if len(t) <= 96 else t[:95].rstrip() + "…",
                          "href": f"/tickets/#{m.group(1)}"})
    return {"open": open_n, "p1": p1, "first": first}


def role_of(p):
    email = (p.get("email") or "").strip().lower()
    if home_cards.can_use(p, "todo"):
        return "owner"
    return "guest" if email.endswith("@invite.local") else "family"


def worst(*states):
    """The worst known state; "unknown" only when nothing is known (one missing reading is a dash, not a fault)."""
    known = [x for x in states if x in ("bad", "warn", "ok")]
    return min(known, key=["bad", "warn", "ok"].index) if known else "unknown"


# ---------- Fans & temps (Jason only, 2026-11-24) ----------
# Jason, 11-24: "PC fan noise is louder; I need to monitor all the fans and the HDDs and SSDs". One row per fan,
# key temperature and drive, each with a bar. Every number that turns a row amber or red is an alert rule of
# ~/hwmon/hw_watch.py (the job that mails him); nothing new is invented here. test_home_v2 reads hw_watch.py and
# fails if one of these drifts from it.
PROM = "http://127.0.0.1:9090"
HW = {"pump_slow": 3000,                        # pump below this: red (lowest normal seen 4,355)
      "pump_swing": 2500,                       # pump moving more than this inside 10 min: amber
      "cpu_fan_slow": 800, "cpu_fan_hot": 70,   # CPU fan below 800 rpm while the CPU is over 70 C: red
      "gpu_fan_hot": 75,                        # GPU fan at 0 while the GPU is over 75 C: red (0 below: zero-RPM mode)
      "gpu_starts": 30,                         # GPU fan starts in the last hour: amber
      "cpu_hot": 90,                            # CPU over 90 C (5-minute max): red
      "hdd_hot": 55, "ssd_hot": 70,             # drive temperature: red
      "parks_24h": 2000, "parks_1h": 500,       # hard-drive head parks: amber
      "stale_s": 600}                           # fan data older than this while the PC is up: amber
SMART_BAD = ("reallocated", "pending", "uncorrectable", "reported_uncorrect", "media_errors")  # hw_watch COUNTERS
PUMP_SENSOR = "System Fan #4 / Pump"
# sensor -> (label, bar top rpm, normal low, normal high). Normal = the min..max Prometheus holds for 11-21..11-24
# (3 days of the 5 s noise logger, queried 11-24). The bar only draws that band; it never sets a colour.
FANS = [(PUMP_SENSOR, "Pump", 7000, 4355, 6618), ("CPU Fan", "CPU fan", 2500, 1487, 1951),
        ("CPU Optional Fan", "CPU fan 2", 2500, 1207, 1615), ("System Fan #1", "Case fan 1", 2000, None, None),
        ("System Fan #2", "Case fan 2", 2000, None, None), ("System Fan #3", "Case fan 3", 2000, None, None),
        ("GPU Fan 1", "GPU fan 1", 2000, 0, 1624), ("GPU Fan 2", "GPU fan 2", 2000, 0, 1622)]
# hwmon knows these headers are empty: its dashboard (tools/hwmon/hardware-health.json, the fans panel) says
# "System Fan #1-3 read 0 (nothing plugged in)". At 0 they are "not connected" (grey); above 0, a fan was added.
NOT_CONNECTED = {"System Fan #1", "System Fan #2", "System Fan #3"}
# part -> (label, bar range C, normal high C: 3-day max, 11-21..11-24)
TEMPS = [("cpu", "CPU", (20, 100), 84), ("gpu", "GPU", (20, 100), 86)]
# 2026-11-28 (Jason: "put the Pi's fan speed on my card page", after fitting the Pi 5 Active Cooler): node_exporter
# on the Pi already exports node_hwmon_fan_rpm{chip="platform_cooling_fan"} (1,950 rpm at 50 C, pwm 75 of 255).
# The Pi firmware stops the fan when it is cool, so 0 rpm is "resting" below PI["fan_hot"], "stopped" (red) above.
PI = {"fan_top": 8000,     # bar top rpm (the Active Cooler tops out near 8,000)
      "fan_hot": 60,       # fan at 0 rpm while the Pi is over this C: red
      "hot": 80}           # Pi CPU over this C: red (it throttles at 85)


def _prom(expr, seconds=None):
    """One read-only Prometheus query (3 s cap). seconds: a range query over the last N seconds, 15 s step."""
    if seconds:
        now = time.time()
        url = f"{PROM}/api/v1/query_range?" + urllib.parse.urlencode(
            {"query": expr, "start": now - seconds, "end": now, "step": 15})
    else:
        url = f"{PROM}/api/v1/query?" + urllib.parse.urlencode({"query": expr})
    return json.loads(urllib.request.urlopen(url, timeout=3).read())["data"]["result"]


def hw_readings():
    """Everything the Fans & temps card needs, the same series hw_watch.py reads. Raises if Prometheus is down
    (cached() turns that into None: the card says so instead of showing old numbers)."""
    v = lambda r: float(r["value"][1])  # noqa: E731
    up = _prom('up{job="pc"}')
    age = _prom('time() - windows_textfile_mtime_seconds{file=~".*pc_noise.prom"}')
    swing = _prom(f'max_over_time(pc_noise_fan_rpm{{fan="{PUMP_SENSOR}"}}[10m])'
                  f' - min_over_time(pc_noise_fan_rpm{{fan="{PUMP_SENSOR}"}}[10m])')
    hot = _prom('max_over_time(pc_noise_temp_c{part="cpu"}[5m])')
    starts = {}
    for s in _prom('pc_noise_fan_rpm{fan=~"GPU Fan [12]"}', 3600):   # same count as hw_watch: 0 -> >0 steps
        vals = [float(x) for _, x in s["values"]]
        starts[s["metric"].get("fan")] = sum(1 for a, b in zip(vals, vals[1:]) if a == 0 and b > 0)
    parks = {}
    for win in ("24h", "1h"):
        for r in _prom(f'increase(hw_smart{{field="load_unload",kind="hdd"}}[{win}])'):
            parks.setdefault(f'{r["metric"].get("machine")}|{r["metric"].get("drive")}', {})[win] = v(r)
    nas_ok = _prom("max_over_time(hw_nas_ok[2h])")
    pi_fan = _prom('node_hwmon_fan_rpm{job="pi",chip="platform_cooling_fan"}')
    pi_temp = _prom('max(node_hwmon_temp_celsius{job="pi"})')
    keep = ("machine", "drive", "kind", "field")   # no serials or models: the card does not need them
    return {"pc_up": any(v(r) == 1 for r in up) if up else None,
            "fan_age": v(age[0]) if age else None,
            "fans": {r["metric"].get("fan"): v(r) for r in _prom("pc_noise_fan_rpm")},
            "temps": {r["metric"].get("part"): v(r) for r in _prom("pc_noise_temp_c")},
            "cpu_5m": v(hot[0]) if hot else None, "pump_swing": v(swing[0]) if swing else None,
            "gpu_starts": starts, "parks": parks, "nas_ok": v(nas_ok[0]) if nas_ok else 0,
            "pi_fan": v(pi_fan[0]) if pi_fan else None, "pi_temp": v(pi_temp[0]) if pi_temp else None,
            "smart": [{**{k: r["metric"].get(k) for k in keep}, "value": v(r)} for r in _prom("hw_smart")],
            "nas": [{k: r["metric"].get(k) for k in ("kind", "name", "status")} for r in _prom("hw_nas_state")]}


def _row(group, label, value, unit, status, word, scale=None, normal=None, detail=None):
    it = {"group": group, "label": label, "value": None if value is None else round(value), "unit": unit,
          "status": status, "word": word}
    if scale:
        it["min"], it["max"] = scale
    if normal:
        it["lo"], it["hi"] = normal
    if detail:
        it["detail"] = detail
    return it


def fan_state(sensor, v, cpu, gpu, swing, starts):
    """-> (status, word, detail) for one fan reading, by hw_watch's rules. status "off" = nothing connected."""
    if sensor in NOT_CONNECTED and v == 0:
        return "off", "not connected", None
    if sensor == PUMP_SENSOR:
        if v < HW["pump_slow"]:
            return "bad", "too slow", f"alert below {HW['pump_slow']:,} rpm"
        if swing is not None and swing > HW["pump_swing"]:
            return "warn", "swinging", f"{swing:,.0f} rpm in 10 min"
        return "ok", "normal", None
    if sensor.startswith("CPU") and v < HW["cpu_fan_slow"] and cpu is not None and cpu > HW["cpu_fan_hot"]:
        return "bad", "too slow", f"CPU at {cpu:.0f} °C"
    if sensor.startswith("GPU"):
        if v == 0 and gpu is not None and gpu > HW["gpu_fan_hot"]:
            return "bad", "stopped", f"GPU at {gpu:.0f} °C"
        if (starts or 0) > HW["gpu_starts"]:
            return "warn", "cycling", f"started {starts} times in the last hour"
        if v == 0:
            return "ok", "resting", "zero-RPM mode while the GPU is cool"
    if v == 0:
        return "warn", "no reading", None
    return "ok", "normal", None


def _drive_label(mach, drive, kind):
    """'PC C: NVMe', 'NUC vault', 'NAS drive 2', 'DX517 drive 3', 'NAS cache SSD 1'."""
    m = re.match(r"Drive (\d+) \(DX517-\d+\)$", drive or "")
    if m:
        return f"DX517 drive {m.group(1)}"
    if mach == "nas":
        return "NAS " + (drive or "?").replace("Cache device", "cache SSD").replace("Drive", "drive")
    name = {"supernova": "PC", "nuc": "NUC"}.get(mach, mach or "?")
    kinds = {"nvme": "NVMe", "hdd": "HDD", "ssd": "SSD"}
    return f"{name} {drive}" + (f" {kinds.get(kind, kind or '')}".rstrip() if mach == "supernova" else "")


def _storage_label(kind, name):
    m = re.search(r"(\d+)$", name or "")
    n = m.group(1) if m else ""
    return {"pool": f"Pool {n}", "volume": f"Volume {n}", "cache": f"SSD cache, volume {n}"}.get(kind, name or "?")


def drive_rows(smart, nas, parks):
    """One row per drive: temperature on the bar, SMART health and DSM status folded into the status word."""
    drives = {}
    for m in smart or []:
        d = drives.setdefault((m.get("machine"), m.get("drive")), {"kind": m.get("kind"), "f": {}})
        d["f"][m.get("field")] = m["value"]
    nas_disk = {m.get("name"): m.get("status") or "" for m in nas or [] if m.get("kind") == "disk"}
    where = {"supernova": 0, "nuc": 1, "nas": 2}
    rows = []
    for (mach, drive), d in sorted(drives.items(), key=lambda x: (where.get(x[0][0], 3), "DX517" in (x[0][1] or ""),
                                                                   x[0][1] or "")):
        f, hdd = d["f"], d["kind"] == "hdd"
        limit = HW["hdd_hot"] if hdd else HW["ssd_hot"]
        dsm = nas_disk.get(drive, "normal") if mach == "nas" else "normal"
        in_use = dsm != "not_use"
        errs = [f"{f[k]:,.0f} {k.replace('_', ' ')}" for k in SMART_BAD if (f.get(k) or 0) > 0]
        t, found = f.get("temp_c"), []    # (status, word, detail)
        if f.get("passed") == 0:
            found.append(("bad", "SMART failed", None))
        if (f.get("critical_warning") or 0) != 0:
            found.append(("bad", "NVMe warning", f"critical warning {f['critical_warning']:g}"))
        if errs and in_use:
            found.append(("bad", "errors", ", ".join(errs)))
        if t is not None and t > limit:
            found.append(("bad", "too hot", f"alert above {limit} °C"))
        if not dsm.startswith("normal"):
            found.append(("warn", "out of use", "DSM took it out of use" + (": " + ", ".join(errs) if errs else ""))
                         if dsm == "not_use" else ("bad", dsm.split(" ")[0], dsm))
        p = (parks or {}).get(f"{mach}|{drive}", {})
        if (p.get("24h") or 0) > HW["parks_24h"] or (p.get("1h") or 0) > HW["parks_1h"]:
            found.append(("warn", "head parking", f"{p.get('24h', 0):,.0f} parks in 24 h"))
        st, word, detail = min(found, key=lambda x: ["bad", "warn"].index(x[0])) if found else ("ok", "healthy", None)
        rows.append(_row("PC and NUC drives" if mach != "nas" else "NAS disks", _drive_label(mach, drive, d["kind"]),
                         t, "°C", st, word, (20, 60) if hdd else (20, 80), (None, limit), detail))
    kinds = {"pool": 0, "volume": 1, "cache": 2}
    for m in sorted((m for m in nas or [] if m.get("kind") in kinds), key=lambda m: (kinds[m["kind"]], m.get("name") or "")):
        # pools, volumes, SSD cache: any status but "normal" is an alert (hw_watch severity 2)
        s = m.get("status") or ""
        ok = s.startswith("normal")
        rows.append(_row("NAS storage", _storage_label(m.get("kind"), m.get("name")), None, None,
                         "ok" if ok else "bad", "normal" if ok else (s.split(" ")[0] or "unknown"),
                         detail=None if ok or " " not in s else s))
    return rows


def pi_rows(fan, temp):
    """The Pi 5's fan and CPU temperature (2026-11-28). The PC's stale rule does not apply: these come from the Pi.
    None = no reading (the Pi is off or its exporter is not answering), shown as a dash, never a fake 0."""
    if fan is None:
        fst, fword, fdet = "unknown", "no reading", None
    elif fan == 0 and temp is not None and temp > PI["fan_hot"]:
        fst, fword, fdet = "bad", "stopped", f"Pi at {temp:.0f} °C"
    elif fan == 0:
        fst, fword, fdet = "ok", "resting", "the Pi is cool, so its fan is off"
    else:
        fst, fword, fdet = "ok", "normal", None
    rows = [_row("Fans", "Pi 5 fan", fan, "rpm", fst, fword, (0, PI["fan_top"]), detail=fdet)]
    if fst == "bad":
        rows[-1]["crash"] = True
    if temp is None:
        tst, tword, tdet = "unknown", "no reading", None
    elif temp > PI["hot"]:
        tst, tword, tdet = "bad", "too hot", f"alert above {PI['hot']} °C"
    else:
        tst, tword, tdet = "ok", "normal", None
    rows.append(_row("Temperatures", "Pi 5 CPU", temp, "°C", tst, tword, (20, 90), (None, PI["hot"]), tdet))
    return rows


def hw_rows(r):
    """Readings (hw_readings()) -> card items, fixed order: fans, temperatures, PC/NUC drives, NAS disks, storage."""
    fans, temps = r.get("fans") or {}, r.get("temps") or {}
    cpu, gpu, pc_up = temps.get("cpu"), temps.get("gpu"), r.get("pc_up")
    stale = bool(pc_up) and (r.get("fan_age") is None or r["fan_age"] > HW["stale_s"])
    rows = []
    for sensor, label, top, lo, hi in FANS:
        v = fans.get(sensor)
        if not pc_up or v is None:
            st, word, detail = "unknown", "no reading", "the PC is off" if pc_up is False else None
        else:
            st, word, detail = fan_state(sensor, v, cpu, gpu, r.get("pump_swing"), (r.get("gpu_starts") or {}).get(sensor))
        rows.append(_row("Fans", label, v if pc_up else None, "rpm", st, word, (0, top),
                         (lo, hi) if hi is not None else None, detail))
        # v2.1: a failing fan, or one at 0 that should spin (an unexplained 0 is "warn" above), is drawn as a
        # meteor crashing into its row. "off" (nothing plugged in) and GPU "resting" never crash.
        if pc_up and v is not None and (st == "bad" or (st == "warn" and v == 0)):
            rows[-1]["crash"] = True
    for part, label, rng, hi in TEMPS:
        v = temps.get(part)
        if not pc_up or v is None:
            st, word, detail = "unknown", "no reading", "the PC is off" if pc_up is False else None
        elif part == "cpu" and max(v, r.get("cpu_5m") or 0) > HW["cpu_hot"]:
            st, word, detail = "bad", "too hot", f"alert above {HW['cpu_hot']} °C"
        elif part == "gpu" and v > HW["gpu_fan_hot"] and any(fans.get(f) == 0 for f in ("GPU Fan 1", "GPU Fan 2")):
            st, word, detail = "bad", "fan stopped", f"a GPU fan is at 0 above {HW['gpu_fan_hot']} °C"
        else:
            st, word, detail = "ok", "normal", None
        rows.append(_row("Temperatures", label, v if pc_up else None, "°C", st, word, rng, (None, hi), detail))
    if stale:   # hw_watch: "fan data stopped" is an amber condition; the numbers may be old
        for it in rows:
            if it["status"] == "ok":
                it.update(status="warn", word="stale", detail="the noise logger stopped writing 10+ min ago")
    rows += pi_rows(r.get("pi_fan"), r.get("pi_temp"))   # after the PC stale rule: the Pi has its own exporter
    rows += drive_rows(r.get("smart"), r.get("nas"), r.get("parks"))
    if not r.get("nas_ok"):
        rows.append(_row("NAS storage", "NAS readings", None, None, "warn", "not read", detail="no read for 2 hours"))
    return rows


def fans_card(r, now):
    """Jason's "Fans & temps" card. r None = Prometheus did not answer: an honest unknown card, no old numbers."""
    dash = "/grafana/d/hw-health/"
    base = {"id": "fans", "kind": "fans", "title": "Fans & temps", "icon": "fan", "theme_hint": "health", "zone": "metrics",
            "size": "wide", "href": dash, "page": dash, "actions": [{"label": "Open the hardware dashboard", "href": dash}]}
    if r is None:
        return {**base, "status": "unknown", "accent": "#8f86a8", "items": [], "updated": None,
                "line": "No readings right now: Prometheus did not answer. Trying again every minute."}
    items = hw_rows(r)
    status = worst(*(i["status"] for i in items))
    probs = sorted((i for i in items if i["status"] in ("bad", "warn")), key=lambda i: i["status"] != "bad")
    line = ("Every fan, temperature and drive is normal." if not probs else
            f"{probs[0]['label']}: {probs[0]['word']}" + (f" (+{len(probs) - 1} more)" if len(probs) > 1 else ""))
    return {**base, "status": status, "accent": {"ok": "#5fd3a6", "warn": "#f2b441", "bad": "#ff5d7a"}.get(status, "#8f86a8"),
            "line": line, "items": items, "updated": now}


def machine_cards(snap, now, net=None):
    """One card per machine. v2.1: Download / Upload rows (bits/s, from net_now()); no colour rule exists for
    traffic, so those rows are always "ok" (the number says it)."""
    cards = []
    net = net or {}
    for m in (snap or {}).get("machines") or []:
        up = m.get("up")
        rows = [("CPU", m.get("cpu"), "%", 85, 95), ("Memory", m.get("ram"), "%", 85, 95)]
        if m.get("gpu") is not None or m["id"] == "supernova":
            rows.append(("GPU", m.get("gpu"), "%", 95, 101))
        temp = m.get("temp") if m.get("temp") is not None else m.get("gpu_temp")
        rows.append(("Temperature", temp, "°C", 75, 85))
        for d in (m.get("drives") or [])[:4]:
            rows.append((f"Disk {d['n']}", d.get("v"), "%", 85, 95))
        items, states = [], []
        for label, v, unit, w, b in rows:
            st = "unknown" if v is None else "bad" if v >= b else "warn" if v >= w else "ok"
            states.append(st)
            items.append({"label": label, "value": None if v is None else round(v), "unit": unit, "status": st})
        down, upl = net.get(m["id"], (m.get("down"), m.get("upl")))
        for label, v in (("Download", down), ("Upload", upl)):
            items.append({"label": label, "value": None if v is None or up == 0 else round(v), "unit": "b/s",
                          "status": "unknown" if v is None or up == 0 else "ok"})
        status = "bad" if up == 0 else "unknown" if up is None else worst(*states)
        cards.append({"id": f"machine-{m['id']}", "kind": "machine", "title": m.get("name"), "zone": "metrics",
                      "line": m.get("role"), "status": status, "icon": "server", "theme_hint": "health",
                      "accent": {"ok": "#5fd3a6", "warn": "#f2b441", "bad": "#ff5d7a"}.get(status, "#8f86a8"),
                      "items": items, "updated": (snap or {}).get("at"), "href": "/engine"})
    return cards


def person_cards(p, role, snap, landing, status_of, wx, now, metrics=None, nova=None, net=None, extra=None):
    """metrics: this person sees the metrics zone (owner, or in metrics_grants). nova: {"who", "n"} from
    nova_people()/nova_waiting() (None = unreadable). net: net_now(snap).
    extra (v2.2): {"notes": notes_info() or None, "shelf": shelves() or None, "ctx": app_context()}."""
    extra = extra or {}
    email = (p.get("email") or "").strip().lower()
    metrics = role == "owner" if metrics is None else metrics
    cards = []

    # Day: weather + sun times; the greeting and date are drawn by the page from the visitor's clock.
    if wx:
        items = [{"label": "High", "value": wx["hi"], "unit": "°"}, {"label": "Low", "value": wx["lo"], "unit": "°"},
                 {"label": "Rain", "value": wx["rain"], "unit": "%"}, {"label": "Wind", "value": wx["wind"], "unit": " " + wx.get("wind_unit", "mph")},
                 {"label": "Sunset", "value": wx["sunset"]}]
        cards.append({"id": "day", "kind": "day", "title": wx["place"], "status": "ok", "size": "wide",
                      "endpoint": "wx", "home": True,      # v2.2: the page swaps in the visitor's own city
                      "accent": "#ffb36b", "icon": wx["icon"], "theme_hint": "sky", "items": items,
                      "now": {"temp": wx["temp"], "feels": wx["feels"], "word": wx["word"]},
                      "hours": wx["hours"], "sun": {"rise": wx["sunrise"], "set": wx["sunset"]}, "updated": now})
    else:
        cards.append({"id": "day", "kind": "day", "title": "Today", "status": "unknown", "size": "wide",
                      "endpoint": "wx", "home": True, "accent": "#ffb36b", "icon": "cloud", "theme_hint": "sky", "items": [], "updated": None})

    if role == "owner":
        t = cached("todo", 60, todo_summary)
        cards.append({"id": "todo", "kind": "todo", "title": "Up next", "icon": "check", "theme_hint": "focus",
                      "status": "unknown" if t is None else "ok", "accent": "#f0c75e", "size": "tall",
                      "line": None if t is None else f"{t['open']} open, {t['p1']} marked P1",
                      "items": [] if t is None else t["first"], "href": "/tickets/", "updated": now,
                      "actions": [{"label": "Open the list", "href": "/tickets/"}]})
        a = cached("abyss", 60, abyss_counts)
        cards.append({"id": "abyss", "kind": "abyss", "title": "Abyss", "icon": "eye", "theme_hint": "void",
                      "status": "unknown" if a is None else "ok", "accent": "#ff8a3d",
                      "line": "Your one-time links, last 24 hours", "href": "https://abyss.example.com/",
                      "items": [{"label": "Waiting", "value": None if a is None else a["waiting"]},
                                {"label": "Opened", "value": None if a is None else a["opened"]},
                                {"label": "Burned", "value": None if a is None else a["burned"]}],
                      "updated": now if a is not None else None})
    if role in ("owner", "family"):
        ns, ns_detail = status_of("https://drop.example.com/")
        pid = ((nova or {}).get("who") or {}).get(email)
        n = (nova or {}).get("n")
        if n is None:
            wait = {"label": "Waiting for you", "value": None, "detail": "The relay did not answer"}
        elif not pid:
            wait = {"label": "Waiting for you", "value": None, "detail": "Not set up for Novashare yet"}
        else:
            k = n.get(pid, 0)
            wait = {"label": "Waiting for you", "value": k, "detail": None if k else "Nothing to pick up"}
        cards.append({"id": "novashare", "kind": "novashare", "title": "Novashare", "icon": "share",
                      "theme_hint": "focus", "status": ns, "accent": "#b388ff", "line": ns_detail,
                      "href": "https://drop.example.com/", "items": [wait], "updated": now})
    if role in ("owner", "family"):
        # The page connects it: the ICS link lives only in this person's browser (localStorage) and goes only to
        # the stateless /home/cal/ proxy. The server knows nothing about it, so "unknown" until the page says.
        cards.append({"id": "calendar", "kind": "calendar", "title": "Calendar", "icon": "calendar",
                      "theme_hint": "focus", "status": "unknown", "accent": "#9fd3ff",
                      "line": "Connect your calendar to see today's events here.", "items": [], "updated": None,
                      "endpoint": "/home/cal/events"})
    # v2.2: what the person filled in (notes, profile), their shelf, and photos (placeholder) -- for everyone
    page = landing.get(email)
    n = extra.get("notes")
    if n:
        items = [{"label": x["title"], "detail": x["updated"][:10] or None, "href": page} for x in n["notes"]]
        cards.append({"id": "notes", "kind": "notes", "title": "Your notes", "icon": "doc", "theme_hint": "paper",
                      "status": "ok", "accent": "#FFD58A", "href": page,
                      "line": (f"{n['n']} open note{'s' if n['n'] != 1 else ''}" if n["n"] else None),
                      "items": items, "profile": n["profile"], "updated": now,
                      "actions": [{"label": "Open your page", "href": page}] if page else []})
    sh = extra.get("shelf")
    if sh is not None and home_cards.can_use(p, "read"):
        slug = page_slug(email, landing)
        own = (sh.get("people") or {}).get(slug) if slug else None
        books = own or sh.get("shared") or []
        cards.append({"id": "shelf", "kind": "shelf", "title": "Your shelf" if own else "New on the shelf",
                      "icon": "book", "theme_hint": "paper", "status": "ok" if books else "unknown", "accent": "#7dc98f",
                      "line": "Newest in your library" if own else "Newest in the shared library",
                      "items": [{"label": b["title"], "at": b["at"]} for b in books], "href": "/read/",
                      "actions": [{"label": "Open the Reader", "href": "/read/"}], "updated": now})
    cards.append({"id": "photos", "kind": "photos", "title": "Photos of you", "icon": "camera",
                  "theme_hint": "warm", "status": "soon", "accent": "#ffb36b",
                  "line": "Photos you are in will show here once the gallery is ready. Safe-for-work photos only.",
                  "items": [], "updated": None})
    if metrics:
        cards += machine_cards(snap, now, net)
        cards.append(latency_card(cached("latency", 50, latency), now))
        cards.append(fans_card(cached("hw", 60, hw_readings), now))
    if metrics:
        try:  # the other job's Hardware card, if it is published in this contract
            hw = json.loads(HARDWARE_CARD.read_text())
            if isinstance(hw, dict) and hw.get("kind") and hw.get("title"):
                cards.append({**hw, "id": "hardware", "zone": "metrics"})
        except (OSError, ValueError):
            # 2026-11-24: the hardware job publishes its tile through home_cards.hardware_tile(), not the card
            # file; convert that tile to this contract so Jason's page shows it (worst item first).
            try:
                import home_cards as _hc   # aliased: a bare import made home_cards local to this function
                t = _hc.hardware_tile()
            except Exception:
                t = None
            if t:
                st = {"#4fc79b": "ok", "#f0c75e": "warn", "#e86a6a": "bad"}.get(t.get("accent"), "warn")
                cards.append({"id": "hardware", "kind": "hardware", "title": "Hardware", "icon": "chip",
                              "zone": "metrics", "theme_hint": "health", "status": st, "accent": t.get("accent"),
                              "line": t.get("line"), "page": t.get("href"), "items": [], "updated": now})

    # Apps: the person's own page first, then their granted catalog, owner extras last.
    tiles = []
    if landing.get(email):
        tiles.append(("", "Your page", "Your notes, cards and library.", landing[email], "#FFD58A"))
    tiles += [(s, n, l, h, c) for app, s, n, l, h, c in home_cards.CATALOG if home_cards.can_use(p, app)]
    if role == "owner":
        tiles += OWNER_APPS
    for shelf, name, line, href, accent in tiles:
        st, detail = status_of(href)
        icon, hint = LOOK.get(name, ("dot", "tool"))
        card = {"id": "app-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"), "kind": "app",
                "title": name, "line": LINE.get(name, line), "shelf": shelf or "Yours", "href": href,
                "status": st, "accent": accent, "icon": icon, "theme_hint": hint,
                "items": [{"label": "Status", "detail": detail}], "updated": now}
        ctx = (extra.get("ctx") or {}).get(name)
        if ctx:
            card["ctx"] = ctx          # v2.2 (T1005 part 1): one shared, non-personal line from the app itself
        cards.append(card)
    return order(cards, role)


# v2.2: Jason's order for every person: weather, apps, notes/profile, shelf, (the rest), photos, metrics last.
# The page draws those zones itself; this keeps the file in the same order for anything else that reads it.
WEIGHT = {"owner": {"day": 90, "notes": 88, "shelf": 87, "todo": 85, "calendar": 75, "abyss": 70, "novashare": 65,
                    "photos": 40, "machine": 30, "fans": 29, "hardware": 28, "latency": 27, "app": 10},
          "family": {"day": 90, "notes": 88, "shelf": 87, "calendar": 70, "novashare": 60, "photos": 40, "machine": 30,
                     "latency": 29, "fans": 28, "hardware": 27, "app": 10},
          "guest": {"day": 90, "notes": 88, "shelf": 87, "photos": 40, "app": 10}}


def order(cards, role):
    """Importance per person; anything broken floats up inside its group (apps stay a group)."""
    w = WEIGHT[role]
    bump = {"bad": 30, "warn": 12}
    for i, c in enumerate(cards):
        # v2.2: zones first (metrics after everything personal, apps still a group at the end), then weight
        zone = 2 if c["kind"] == "app" else 1 if c.get("zone") == "metrics" else 0
        c["_k"] = (zone, -(w.get(c["kind"], 20) + (0 if c["kind"] == "app" else bump.get(c["status"], 0))), i)
    cards.sort(key=lambda c: c["_k"])
    for c in cards:
        c.pop("_k")
    return cards


def build_all(snap, people=None, landing=None):
    """-> {email: document}. Probes each distinct app check once, together."""
    if people is None:
        people = json.loads(subprocess.run(["docker", "exec", "auth-nuc", "cat", "/data/people.json"],
                                           capture_output=True, text=True, check=True, timeout=20).stdout)
    if landing is None:
        try:
            landing = json.loads(home_cards.LANDING.read_text())
        except (OSError, ValueError):
            landing = {}
    now = int(time.time())
    kuma = (snap or {}).get("uptime")
    hrefs = {x[4] for x in home_cards.CATALOG}
    hrefs |= {a[3] for a in OWNER_APPS} | set(landing.values())
    specs = {h: check_for(h) for h in hrefs}
    uniq = {repr(s): s for s in specs.values()}
    with ThreadPoolExecutor(max_workers=8) as ex:
        res = dict(zip(uniq, ex.map(lambda s: probe(s, kuma), uniq.values())))
    status_of = lambda h: res.get(repr(check_for(h)), ("unknown", "No check for this page yet"))  # noqa: E731
    wx = cached("weather", 900, weather)
    grants = metrics_grants()
    who = cached("nova_who", 300, nova_people) or {}
    nova = {"who": who, "n": cached("nova", 60, nova_waiting)}
    net = net_now(snap)
    live = cached("owncast", 30, owncast_live)
    shelf = cached("shelf", 1800, shelves)                  # v2.2: Kavita's folders, newest first
    ctx = app_context(shelf)
    themes = theme_choices()
    layouts = layout_choices()
    key = os.environ.get(SEED_KEY_ENV) or ""
    emails = [(p.get("email") or "").strip().lower() for p in people]
    ids = seed_ids([e for e in emails if e and "/" not in e and not e.startswith(".")]) if key else {}
    known = [x for pair in net.values() for x in pair if x is not None]
    bps = sum(known) if known else None                     # nothing known: null, never a fake 0
    docs = {}
    for p in people:
        email = (p.get("email") or "").strip().lower()
        if not email or "/" in email or email.startswith("."):
            continue
        role = role_of(p)
        sees = role == "owner" or (role == "family" and email in grants)   # guests never: invite links are shared
        slug = page_slug(email, landing)
        notes = cached("notes-" + slug, 120, lambda slug=slug: notes_info(slug)) if slug else None
        doc = {"v": 2, "at": now, "who": (p.get("name") or email.split("@")[0]).strip().split(" ")[0],
               "role": role, "theme": themes.get(email) or ROLE_THEME[role], "layout": layouts.get(email, "classic"),
               "metrics": sees, "city": {"live": live},
               "cards": person_cards(p, role, snap, landing, status_of, wx, now, sees, nova, net,
                                     {"notes": notes, "shelf": shelf, "ctx": ctx})}
        if ids.get(email):
            doc["seed"] = seed_of(key, ids[email])
        if sees:
            doc["city"]["bps"] = None if bps is None else round(bps)
        else:   # belt and braces: no metric card ever reaches a person without the grant
            doc["cards"] = [c for c in doc["cards"] if c.get("zone") != "metrics" and c["kind"] not in METRIC_KINDS]
        if role == "owner" and snap:
            doc["alert"] = snap.get("alert")
        docs[email] = scrub(doc)
    return docs


def write_all(snap, out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    keep = set()
    for email, doc in build_all(snap).items():
        name = f"{email}.json"
        tmp = out / f".{name}.tmp"
        tmp.write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, out / name)
        keep.add(name)
    for f in out.glob("*.json"):  # someone removed from the list loses their file
        if f.name not in keep:
            f.unlink()
    return len(keep)


if __name__ == "__main__":
    if "--dry-run" in sys.argv:
        import wall_snapshot
        dest = Path(sys.argv[sys.argv.index("--dry-run") + 1])
        print("wrote", write_all(wall_snapshot.snapshot(), dest), "files to", dest)
