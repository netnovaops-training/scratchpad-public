#!/usr/bin/env python3
"""news_events.py - T1095 (2026-11-28): turn local news stories about events into dated events for the city pages.

Design approved by Jason 11-28 (6 steps): read each story the news job kept, take a schema.org Event (JSON-LD) when
the page has one, else look for a date phrase and a known venue in the story text; give every story a status
(verified / unclear / dead / not_event); re-check verified links daily; keep a rolling file the Wednesday events pull
merges. Only "verified" events reach the page. "unclear" ones go to Jason's Wednesday email, never the page.

    python3 news_events.py vegas      reads tour/vegas/news.json, writes learning-src/vegas_news_events.json
    python3 news_events.py capital    same for tour/capital (capital_news_events.json)

Verified means: a JSON-LD Event (not BroadcastEvent, which is a live stream) with a future startDate, OR exactly one
future date phrase in the story body (within 60 days) plus a known venue name in the same sentence. Known venues: places
already geocoded for the city's events, the hand-kept ongoing list, and named non-school OpenStreetMap places with
names of at least two words and 10 letters (short names like "The Park" matched too much).

Safety: story URLs come from RSS feeds (untrusted). Only http(s); every hop of a redirect must resolve to a public
address (no 127.0.0.1, LAN or Tailscale targets); 2 MB read cap; 20 s timeout. Text is stored as plain text and the
page escapes it again. Event links are always the story URL (already http(s)-checked).
"""
import html
import ipaddress
import json
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HOME = Path.home()
UA = "Mozilla/5.0 community-events-map/1.0"
CITIES = {
    "vegas": {"tz": "America/Los_Angeles", "dir": "vegas", "geo": "vegas_geo.json", "region": "Clark County, Nevada"},
    "capital": {"tz": "America/New_York", "dir": "capital", "geo": "capital_geo.json", "region": "Capital District, New York"},
}
EVENT_TOPICS = {"Holidays and events", "Shows and comedy", "Free and deals", "Veterans", "Black community",
                "Food help", "Seniors"}
AHEAD = 60        # days: a date further out than this is not "this season's" event
KEEP = 14         # days an entry stays after its story left the news file or its event passed
MON = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "robin", "jul", "aug", "sep", "oct", "nov", "dec"])}
DATE_RX = re.compile(r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|"
                     r"Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b"
                     r"(?:,?\s+(20\d\d))?", re.I)
TIME_RX = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s?m\b\.?", re.I)
WHEN_WORDS = re.compile(r"\b(this weekend|tonight|tomorrow|on (mon|tues|wednes|thurs|fri|satur|sun)day)\b", re.I)


# ---------- safe fetch ----------
def _public(host: str) -> bool:
    """True when every address the host resolves to is a public one."""
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    return bool(infos) and all(ipaddress.ip_address(i[4][0]).is_global for i in infos)


class _Hops(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlparse(newurl)
        if u.scheme not in ("http", "https") or not _public(u.hostname or ""):
            raise urllib.error.URLError("redirect to a non-public address refused")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPEN = urllib.request.build_opener(_Hops)


def fetch(url: str) -> tuple:
    """(http status, page text). Status 0 = network error or refused address."""
    time.sleep(1.5)  # polite: two fast runs in a row on 11-28 got 24 of 83 stories refused (403)
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not _public(u.hostname or ""):
        return 0, ""
    try:
        with _OPEN.open(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r:
            return r.status, r.read(2_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001 - timeouts, TLS, refused redirects: all "try again tomorrow"
        return 0, ""


# ---------- reading a story ----------
def plain(s: str) -> str:
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", s or "", flags=re.S | re.I)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s).strip()


def jsonld(page: str) -> list:
    """Every JSON-LD object on the page, flattened (lists and @graph opened up)."""
    out = []
    for block in re.findall(r"<script[^>]+application/ld\+json[^>]*>(.*?)</script>", page, re.S | re.I):
        try:
            data = json.loads(block.strip())
        except ValueError:
            continue
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack += x
            elif isinstance(x, dict):
                out.append(x)
                stack += x.get("@graph", []) if isinstance(x.get("@graph"), list) else []
    return out


def _types(o: dict) -> list:
    t = o.get("@type", [])
    return t if isinstance(t, list) else [t]


def body_text(page: str, objs: list) -> str:
    """The story itself, not the menus: articleBody, else the <article> element, else the whole page."""
    for o in objs:
        if isinstance(o.get("articleBody"), str) and len(o["articleBody"]) > 200:
            return plain(o["articleBody"])
    m = re.search(r"<article\b.*?</article>", page, re.S | re.I)
    return plain(m.group(0) if m else page)


def ld_events(objs: list, tz: ZoneInfo, today: date) -> list:
    out = []
    for o in objs:
        ts = _types(o)
        if not any(str(t).endswith("Event") for t in ts) or "BroadcastEvent" in ts or not o.get("startDate"):
            continue
        try:
            when = datetime.fromisoformat(str(o["startDate"]).replace("Z", "+00:00"))
        except ValueError:
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=tz)
        if not (today <= when.astimezone(tz).date() <= today + timedelta(days=AHEAD)):
            continue
        loc = o.get("location") or {}
        loc = loc[0] if isinstance(loc, list) and loc else loc
        place = plain(loc.get("name", "")) if isinstance(loc, dict) else plain(str(loc))
        out.append({"title": plain(str(o.get("name", "")))[:140], "when": when.astimezone(tz).isoformat(),
                    "place": place[:120], "how": "schema.org Event"})
    return out


def dates_in(text: str, tz: ZoneInfo, today: date) -> list:
    """Distinct future dates (within AHEAD days) written in the text, each with the first time near it."""
    found = {}
    for m in DATE_RX.finditer(text):
        mon, day = MON[m.group(1)[:3].lower()], int(m.group(2))
        year = int(m.group(3)) if m.group(3) else today.year
        try:
            d = date(year, mon, day)
            if not m.group(3) and d < today - timedelta(days=1):  # "Jan. 3" written in December
                d = date(year + 1, mon, day)
        except ValueError:
            continue
        if not (today <= d <= today + timedelta(days=AHEAD)) or d in found:
            continue
        # the time is often written before the date ("7 p.m. Dec. 4"): take the nearest one within 120 letters
        before = text[max(0, m.start() - 80):m.start()]
        near = [(x.start(), x) for x in TIME_RX.finditer(text[m.end():m.end() + 120])]
        near += [(len(before) - x.end(), x) for x in TIME_RX.finditer(before)]
        t = min(near, key=lambda n: n[0])[1] if near else None
        hm = None
        if t:
            h = int(t.group(1)) % 12 + (12 if t.group(3).lower() == "p" else 0)
            hm = (h, int(t.group(2) or 0))
        found[d] = (hm, m.start())
    return [(d, hm, pos) for d, (hm, pos) in sorted(found.items())]


def venues(city: str) -> dict:
    """Known venue names (lower case) -> (display name, lat, lon or None)."""
    c, out = CITIES[city], {}
    geo = HOME / "learning-src" / c["geo"]
    for name, ll in (json.loads(geo.read_text()) if geo.exists() else {}).items():
        name = name.split(",")[0].strip()  # capital keys are full queries ("X, Albany County, New York")
        if len(name) >= 10 and " " in name:
            out[name.lower()] = (name, *(ll or (None, None)))
    pub = HOME / "nuc-homelab/web/public/tour" / c["dir"]
    try:
        for i in json.loads((pub / "ongoing.json").read_text()).get("items", []):
            p = i.get("place", "")
            if len(p) >= 10 and " " in p:
                out.setdefault(p.lower(), (p, None, None))
        for q in json.loads((pub / "places.json").read_text()):
            if q.get("k") != "school" and len(q["n"]) >= 10 and " " in q["n"]:
                out.setdefault(q["n"].lower(), (q["n"], q["lat"], q["lon"]))
    except (OSError, ValueError):
        pass
    return out


def read_story(item: dict, city: str, tz: ZoneInfo, today: date, known: dict) -> dict:
    """One story -> {status, reason, events}."""
    code, page = fetch(item["url"])
    if code in (404, 410):
        return {"status": "dead", "reason": f"HTTP {code}", "events": []}
    if code != 200 or not page:  # NEWS10 answers 403 now and then (seen 2026-11-28): try again tomorrow
        return {"status": "retry", "reason": f"fetch failed ({code or 'network'})", "events": []}
    objs = jsonld(page)
    evs = ld_events(objs, tz, today)
    if evs:
        for e in evs:
            e["title"] = e["title"] or item["title"]
        return {"status": "verified", "reason": "schema.org Event on the page", "events": evs}
    text = body_text(page, objs)
    ds = dates_in(text, tz, today)
    if not ds:  # "this weekend" alone cannot be put on a calendar, even by hand (first run: 20 such stories)
        return {"status": "not_event", "reason": "no written date" + (" (when in words only)" if WHEN_WORDS.search(text)
                                                                       else ""), "events": []}
    if len(ds) > 1:
        return {"status": "unclear", "reason": f"{len(ds)} different dates in the story", "events": [],
                "dates": [d.isoformat() for d, _, _ in ds][:6]}
    d, hm, pos = ds[0]
    # The place must be in the SAME sentence as the date. First run 11-28: "Troy holiday tree ... Monument Square"
    # matched the square in sentence 1 and "Victorian Stroll ... Dec. 6" in sentence 5, a wrong pairing.
    a = max(text.rfind(". ", 0, pos), text.rfind("? ", 0, pos), text.rfind("! ", 0, pos)) + 1
    b = min([i for i in (text.find(". ", pos), text.find("? ", pos), text.find("! ", pos)) if i >= 0] or [len(text)])
    sentence = text[a:b].lower()
    hits = sorted((k for k in known if k in sentence), key=len, reverse=True)
    if not hits:
        return {"status": "unclear", "reason": "a date but no known place in that sentence", "events": [],
                "dates": [d.isoformat()], "sentence": text[a:b].strip()[:240]}
    name, lat, lon = known[hits[0]]
    when = datetime(d.year, d.month, d.day, *(hm or (0, 0)), tzinfo=tz)
    e = {"title": item["title"][:140], "when": when.isoformat(), "place": name, "how": "date and place in the story",
         "allday": hm is None}
    if lat is not None:
        e["lat"], e["lon"] = lat, lon
    return {"status": "verified", "reason": "one date and a known place in the story", "events": [e]}


def main() -> None:
    city = sys.argv[1]
    c = CITIES[city]
    tz = ZoneInfo(c["tz"])
    today = datetime.now(tz).date()
    store_f = HOME / "learning-src" / f"{city}_news_events.json"
    store = json.loads(store_f.read_text()) if store_f.exists() else {}
    news = json.loads((HOME / "nuc-homelab/web/public/tour" / c["dir"] / "news.json").read_text()).get("items", [])
    known = venues(city)
    counts = {}
    for it in news:
        if it.get("topic") not in EVENT_TOPICS or not re.match(r"https?://", it.get("url", "")):
            continue
        old = store.get(it["url"])
        if old and old["status"] in ("not_event", "unclear", "dead", "blocked"):
            continue  # read once is enough; only "retry" and new stories are read again
        if old and old["status"] == "verified":  # step 5: re-check the link every day
            code, _ = fetch(it["url"])
            if code in (404, 410):
                old.update(status="dead", reason=f"HTTP {code} on re-check", checked=today.isoformat())
            elif code == 200:
                old["checked"] = today.isoformat()
            continue
        if old and old.get("checked") == today.isoformat():
            continue  # a "retry" is tried once a day, not on every run
        r = read_story(it, city, tz, today, known)
        tries = (old or {}).get("tries", 0) + (r["status"] == "retry")
        if tries >= 3:
            r.update(status="blocked", reason=r["reason"] + ", 3 days in a row")
        r.update(title=it["title"], source=it["source"], topic=it["topic"], url=it["url"], tries=tries,
                 first=(old or {}).get("first", today.isoformat()), checked=today.isoformat())
        for e in r["events"]:
            e.update(url=it["url"], source=it["source"])
        store[it["url"]] = r
    in_news = {it["url"] for it in news}
    cutoff = (today - timedelta(days=KEEP)).isoformat()
    for url in list(store):
        s = store[url]
        last = max([e["when"][:10] for e in s.get("events", [])] + [s["first"]])
        if url not in in_news and last < cutoff:
            del store[url]
    for s in store.values():
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    tmp = store_f.with_suffix(".tmp")
    tmp.write_text(json.dumps(store, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(store_f)
    print(f"{datetime.now():%Y-%m-%d %H:%M} {city}: {len(store)} stories, {counts}", flush=True)


def for_week(city: str, start: datetime, end: datetime) -> tuple:
    """For the Wednesday pull: (verified events inside [start, end) in the events.json shape, unclear stories that
    name at least one date inside that week - the only ones worth Jason's time in the email)."""
    f = HOME / "learning-src" / f"{city}_news_events.json"
    store = json.loads(f.read_text()) if f.exists() else {}
    evs, unclear = [], []
    lo, hi = start.date().isoformat(), end.date().isoformat()
    for s in store.values():
        if s["status"] == "unclear" and any(lo <= d < hi for d in s.get("dates", [])):
            unclear.append(s)
        if s["status"] != "verified":
            continue
        for e in s["events"]:
            when = datetime.fromisoformat(e["when"])
            if start <= when < end:
                evs.append({"title": e["title"], "when": e["when"], "place": e["place"] or s["source"],
                            "kind": "news", "tags": [s["topic"]], "senior": s["topic"] == "Seniors",
                            "free": s["topic"] == "Free and deals" and bool(re.search(r"\bfree\b", e["title"], re.I)),
                            "also": [], "url": e["url"], "source": f"{s['source']} (news story)",
                            **({"lat": e["lat"], "lon": e["lon"]} if "lat" in e else {})})
    return evs, unclear


if __name__ == "__main__":
    main()
