#!/usr/bin/env python3
"""vegas_events.py - T1092 step B (2026-11-28): this week's things to do in Las Vegas, for Mom.

Jason: "the Vegas needs to pull events Wednesday at 11 am for Fridays email refresh". Cron runs this Wednesday
11:00 (NUC time, New York). It writes ~/nuc-homelab/web/public/tour/vegas/events.json, which the public page
tour.example.com/vegas/ (map + list, no sign-in) and Mom's Friday letter (weekly_family.vegas_html) both read.
Window: the Friday after the run through the Thursday after that (the week the letter covers).

Sources, all free and keyless (checked 2026-11-28):
  - Las Vegas-Clark County Library District: events.thelibrarydistrict.org/eeventcaldata, the JSON its own public
    calendar uses (Communico). Kept: adult/senior events in the valley; ESL classes, kids-only and outlying
    branches (Mesquite, Laughlin...) dropped.
  - Vegas Golden Knights home games: api-web.nhle.com (NHL's public schedule).
  - Raiders and Aces home games: site.api.espn.com team schedules.
  NOT YET: casino comedy/shows (needs a free Ticketmaster key in Pass, T1092 step C); City of Las Vegas events
  (its calendar API wants page context; the auto-mode classifier refused probing it, so it is left out).
Places are put on the map with OpenStreetMap Nominatim (1 request a second, cached in vegas_geo.json, generic
User-Agent with no personal details). After a run Jason gets one email: how many events, top picks, the link.

    python3 vegas_events.py            pull, write events.json, email Jason
    python3 vegas_events.py --no-mail  pull and write only
"""
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HOME = Path.home()
sys.path.insert(0, str(HOME / "learning-src"))
import news_events  # noqa: E402  T1095: verified events from local news stories
OUT = HOME / "nuc-homelab/web/public/tour/vegas/events.json"
GEO = HOME / "learning-src/vegas_geo.json"
PAGE = "https://tour.example.com/vegas/"
LV = ZoneInfo("America/Los_Angeles")
UA = "community-events-map/1.0"
FAR = ("Mesquite", "Laughlin", "Indian Springs", "Moapa", "Searchlight", "Sandy Valley", "Goodsprings",
       "Mt. Charleston", "Blue Diamond", "Bunkerville", "Overton")
SKIP_TITLE = re.compile(r"\bESL\b|English Conversation|Citizenship|storytime|toddler|baby|babies|teen", re.I)
NOT_ENGLISH = re.compile(r"[áéíóúñ¿¡]", re.I)  # Spanish-language sessions (Mom reads English)
ARENAS = {  # fixed places, no lookup needed
    "T-Mobile Arena": (36.1029, -115.1784), "Allegiant Stadium": (36.0909, -115.1833),
    "Michelob ULTRA Arena": (36.0906, -115.1757),
}


def get(url: str, params: dict | None = None) -> bytes:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 " + UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def window(now: datetime) -> tuple:
    """Next Friday 00:00 through the Thursday after it, Las Vegas time."""
    d = now.astimezone(LV).date()
    fri = d + timedelta(days=(4 - d.weekday()) % 7 or 7) if d.weekday() != 4 else d
    start = datetime(fri.year, fri.month, fri.day, tzinfo=LV)
    return start, start + timedelta(days=7)


def library(start: datetime) -> list:
    req = {"private": False, "date": start.strftime("%Y-%m-%d"), "days": 7, "locations": [], "ages": [], "types": []}
    data = json.loads(get("https://events.thelibrarydistrict.org/eeventcaldata",
                          {"event_type": 0, "req": json.dumps(req)}))
    out, seen = [], {}
    for x in data:
        ages = x.get("ages") or ""
        title = html.unescape(x.get("title") or "").strip()
        loc = html.unescape(x.get("location") or "").strip()
        tags = [t.strip() for t in html.unescape(x.get("tags") or "").replace("Business, Career, & Finance",
                                                                             "Business & Career").split(",") if t.strip()]
        if not title or ("Adults" not in ages and "Seniors" not in ages) or SKIP_TITLE.search(title) \
                or NOT_ENGLISH.search(title) or any(f in loc for f in FAR) or x.get("private_event") == "1":
            continue
        when = datetime.strptime(x["raw_start_time"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=LV)
        key = (title.lower(), loc)
        if key in seen:  # a repeating class: one row, extra dates listed
            seen[key]["also"].append(when.isoformat())
            continue
        try:
            fin = datetime.strptime(x["raw_end_time"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=LV)
        except (KeyError, TypeError, ValueError):
            fin = when + timedelta(hours=1)
        e = {"title": title, "when": when.isoformat(), "end": max(fin, when).isoformat(), "place": loc,
             "kind": "library", "tags": tags,
             "senior": "Seniors" in ages, "free": True, "also": [],
             "url": f"https://events.thelibrarydistrict.org/event/{x['id']}", "source": "Las Vegas-Clark County Library District"}
        seen[key] = e
        out.append(e)
    return out


def hockey(start: datetime, end: datetime) -> list:
    d = json.loads(get("https://api-web.nhle.com/v1/club-schedule-season/VGK/now"))
    out = []
    for g in d.get("games", []):
        when = datetime.fromisoformat(g["startTimeUTC"].replace("Z", "+00:00")).astimezone(LV)
        if g.get("homeTeam", {}).get("abbrev") != "VGK" or not (start <= when < end):
            continue
        opp = g.get("awayTeam", {}).get("commonName", {}).get("default") or g.get("awayTeam", {}).get("abbrev", "")
        out.append({"title": f"Golden Knights vs. {opp}", "when": when.isoformat(),
                    "place": g.get("venue", {}).get("default", "T-Mobile Arena"), "kind": "sports", "tags": ["Hockey"],
                    "senior": False, "free": False, "also": [], "url": "https://www.nhl.com/goldenknights/schedule",
                    "source": "NHL schedule"})
    return out


def espn(league: str, team: str, name: str, start: datetime, end: datetime) -> list:
    d = json.loads(get(f"https://site.api.espn.com/apis/site/v2/sports/{league}/teams/{team}/schedule"))
    out = []
    for ev in d.get("events", []):
        when = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(LV)
        comp = (ev.get("competitions") or [{}])[0]
        teams = comp.get("competitors", [])
        home = [t for t in teams if t.get("homeAway") == "home"]
        away = [t for t in teams if t.get("homeAway") == "away"]
        if not home or home[0].get("team", {}).get("abbreviation", "").lower() != team or not (start <= when < end):
            continue
        opp = away[0].get("team", {}).get("shortDisplayName", "") if away else ""
        out.append({"title": f"{name} vs. {opp}", "when": when.isoformat(),
                    "place": comp.get("venue", {}).get("fullName", ""), "kind": "sports", "tags": [name],
                    "senior": False, "free": False, "also": [], "url": (ev.get("links") or [{}])[0].get("href", ""),
                    "source": "ESPN schedule"})
    return out


TM_VAULT, TM_ITEM = "API keys", "Ticketmaster API key"  # Login item; the Consumer Key goes in its password field


def _tm_key() -> str:
    """The free Ticketmaster Discovery key from Proton Pass, or "" (shows are then skipped, nothing else changes).
    Never printed or logged: errors below are reported without the URL."""
    import subprocess
    env = {"PATH": f"{HOME}/.local/bin:/usr/bin:/bin", "HOME": str(HOME), "PROTON_PASS_KEY_PROVIDER": "fs"}
    try:
        r = subprocess.run(["pass-cli", "item", "view", "--vault-name", TM_VAULT, "--item-title", TM_ITEM,
                            "--field", "password"], capture_output=True, text=True, env=env, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    k = "".join(ch for ch in r.stdout if ch.isalnum())
    return k if r.returncode == 0 and 20 <= len(k) <= 64 else ""


def shows(start: datetime, end: datetime) -> list:
    """Every ticketed show, concert, game and attraction in the Las Vegas market (Ticketmaster DMA 319).
    T1092 step C (2026-11-28, Jason: "Now we need all the shows"). Needs the free key (see _tm_key)."""
    key = _tm_key()
    if not key:
        raise RuntimeError(f'no Ticketmaster key yet (Proton Pass "{TM_VAULT}" / "{TM_ITEM}")')
    out, page = [], 0
    z = lambda d: d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    while page < 10:  # 10 x 200 = the API's 1,000-result ceiling
        try:
            d = json.loads(get("https://app.ticketmaster.com/discovery/v2/events.json",
                               {"apikey": key, "dmaId": 319, "startDateTime": z(start), "endDateTime": z(end),
                                "size": 200, "page": page, "sort": "date,asc", "locale": "*"}))
        except Exception as ex:  # report the error type only: the URL holds the key
            raise RuntimeError(f"Ticketmaster page {page}: {type(ex).__name__}") from None
        for ev in d.get("_embedded", {}).get("events", []):
            st = ev.get("dates", {}).get("start", {})
            if not st.get("dateTime"):
                continue
            when = datetime.fromisoformat(st["dateTime"].replace("Z", "+00:00")).astimezone(LV)
            v = (ev.get("_embedded", {}).get("venues") or [{}])[0]
            cl = (ev.get("classifications") or [{}])[0]
            seg, gen = cl.get("segment", {}).get("name", ""), cl.get("genre", {}).get("name", "")
            pr = [p.get("min") for p in ev.get("priceRanges", []) if p.get("min") is not None]
            e = {"title": ev.get("name", "").strip(), "when": when.isoformat(), "place": v.get("name", ""),
                 "kind": "show", "tags": [t for t in (seg, gen, cl.get("subGenre", {}).get("name", "")) if t and t != "Undefined"],
                 "senior": False, "free": False, "also": [], "url": ev.get("url", ""), "source": "Ticketmaster",
                 "price": min(pr) if pr else None}
            loc = v.get("location") or {}
            if loc.get("latitude"):
                e["lat"], e["lon"] = float(loc["latitude"]), float(loc["longitude"])
            out.append(e)
        if page + 1 >= d.get("page", {}).get("totalPages", 0):
            break
        page += 1
        time.sleep(0.25)  # free tier: 5 requests a second
    return out


# Catalog (2026-11-28, Jason: "catalog by attraction, music, dancing, theater ... food, library, festivities and
# others"). First match wins; comedy first because Mom loves it.
# 2026-11-28 (T1101): \bsing, not sing - "Housing Services Advocate" was landing in Music.
CATS = [
    ("Comedy", r"comed|stand-?up|improv|laugh|funny|comic"),
    ("Music", r"music|concert|jazz|symphon|orchestra|band\b|choir|\bsing|drum|guitar|piano|\bdj\b|open mic|rock|country|hip-?hop|r&b|tribute"),
    ("Dance", r"danc|ballet|salsa|tango|line danc|zumba|folklorico|hula"),
    ("Theater", r"theat|theatre|\bthe play\b|musical|broadway|\bopera\b|drama|cirque|magic|illusion|hypno|puppet"),
    ("Food", r"food|lunch|luncheon|dinner|breakfast|brunch|meal|cook|bak|taste|tasting|wine|beer|pantry|farmers"),
    ("Festivities", r"holiday|festiv|festival|parade|christmas|hanukkah|kwanzaa|new year|tree lighting|celebrat|fair\b|market|santa|lights"),
    ("Sports", r"\bvs\.|hockey|football|basketball|baseball|soccer|boxing|ufc|wrestl|rodeo|race"),
    ("Attractions", r"museum|exhibit|tour\b|zoo|aquarium|gallery|art walk|film|movie|flix|noir|cinema|\(\d{4}\)|show\b|attraction"),
]
SEG = {"Music": "Music", "Sports": "Sports", "Arts & Theatre": "Theater", "Film": "Attractions",
       "Miscellaneous": "Attractions"}


def category(e: dict) -> str:
    # The title decides first. Library tags are too broad ("Entertainment & Theater" covers podcasting and movie
    # nights), so tags only count for Ticketmaster shows, whose genres are exact (checked 2026-11-28).
    texts = [e["title"].lower()] + ([" ".join(e["tags"]).lower()] if e["kind"] == "show" else [])
    for text in texts:
        for name, rx in CATS:
            if re.search(rx, text):
                return name
    if e["kind"] == "show":
        return next((SEG[t] for t in e["tags"] if t in SEG), "Other")
    if e["kind"] == "sports":
        return "Sports"
    return "Library" if e["kind"] == "library" else "Other"


AREAS = {  # rough centres; each event goes to the nearest one
    "The Strip": (36.112, -115.172), "Downtown": (36.169, -115.142), "East Las Vegas": (36.165, -115.085),
    "North Las Vegas": (36.245, -115.140), "Northwest": (36.270, -115.260), "Summerlin": (36.180, -115.300),
    "Spring Valley / Southwest": (36.100, -115.240), "Enterprise / South": (36.035, -115.190),
    "Henderson": (36.035, -115.040), "Boulder City": (35.979, -114.832),
}


def miles(a: tuple, b: tuple) -> float:
    import math
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def area(e: dict) -> str:
    if "lat" not in e:
        return "Other places"
    return min(AREAS, key=lambda k: miles((e["lat"], e["lon"]), AREAS[k]))


def geocode(events: list) -> None:
    cache = json.loads(GEO.read_text()) if GEO.exists() else {}
    for e in events:
        if "lat" in e:  # Ticketmaster already gives the venue's position
            continue
        p = e["place"]
        if p in ARENAS:
            e["lat"], e["lon"] = ARENAS[p]
            continue
        if p not in cache:
            time.sleep(1.1)  # Nominatim policy: at most 1 request a second
            try:
                r = json.loads(get("https://nominatim.openstreetmap.org/search",
                                   {"q": f"{p}, Clark County, Nevada", "format": "json", "limit": 1}))
                cache[p] = [float(r[0]["lat"]), float(r[0]["lon"])] if r else None
            except Exception as ex:  # a miss only leaves the pin off the map
                print("geocode failed:", p, ex, flush=True)
                continue
        if cache.get(p):
            e["lat"], e["lon"] = cache[p]
    GEO.write_text(json.dumps(cache, indent=1, sort_keys=True))


def score(e: dict) -> int:
    """Mom's picks: she loves comedy; a veteran; senior-friendly first."""
    t, tags = e["title"].lower(), " ".join(e["tags"]).lower()
    s = 6 * (e.get("cat") == "Comedy")
    s += 4 * bool(re.search(r"veteran|military", t))
    s += 3 * ("entertainment" in tags or e["kind"] == "sports") + 2 * e["senior"]
    s += ("community" in tags) + ("lectures" in tags) + ("health" in tags) + ("music" in t or "movie" in t or "film" in t)
    return s


def picks(events: list, n: int = 5) -> list:
    """Top n by score, at most two games and four library events, so the list stays varied."""
    out, kinds = [], {}
    for e in sorted(events, key=lambda e: (-score(e), e["when"])):
        if kinds.get(e["kind"], 0) >= {"sports": 1, "show": 3}.get(e["kind"], 4):
            continue
        out.append(e)
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
        if len(out) == n:
            break
    return sorted(out, key=lambda e: e["when"])


STORE = HOME / "learning-src/vegas_cal_store.json"
KEEP_PAST = timedelta(days=30)


def _uid(title: str, place: str, when: str) -> str:
    """Same event -> same UID every week, so Apple/Google/Proton update it instead of adding a copy."""
    import hashlib
    return hashlib.sha1(f"{title}|{place}|{when}".encode()).hexdigest()[:20] + "@tour.example.com"


def _ics_text(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> str:
    """RFC 5545: lines over 75 octets continue on the next line after one space."""
    b, out = line.encode(), []
    while len(b) > 75:
        cut = 75 if not out else 74
        while (b[cut] & 0xC0) == 0x80:  # never split a UTF-8 character
            cut -= 1
        out.append(b[:cut].decode())
        b = b[cut:]
    out.append(b.decode())
    return "\r\n ".join(out)


def write_calendars(events: list, out_dir: Path | None = None, store_path: Path | None = None, city: str = "Vegas",
                    region: str = "Las Vegas area, NV", page: str = PAGE, picks_label: str = "Mom's picks",
                    around: str = "Las Vegas") -> None:
    """Two subscribe-able feeds (2026-11-28, Jason: "sharable non duplicatable calendar that syncs up with Proton
    and Apple and Google"): picks.ics (Mom's picks + home games) and all.ics (everything). Every occurrence has a
    stable UID (_uid), and a store keeps events 30 days after they happen, so a weekly refresh never duplicates
    or wipes what is already on someone's calendar. Times are UTC (no VTIMEZONE needed)."""
    # T1101 (2026-11-28): the keyword arguments let capital_events.py reuse this; defaults = the Vegas feeds.
    out_dir, store_path = out_dir or OUT.parent, store_path or STORE
    store = json.loads(store_path.read_text()) if store_path.exists() else {}
    for e in events:
        for when in [e["when"]] + e.get("also", []):
            start = datetime.fromisoformat(when)
            first = datetime.fromisoformat(e["when"])
            end = start + (datetime.fromisoformat(e["end"]) - first if e.get("end") else timedelta(hours=3))
            uid = _uid(e["title"], e["place"], when)
            store[uid] = {"title": e["title"], "start": start.isoformat(), "end": end.isoformat(),
                          "place": e["place"], "url": e["url"], "source": e["source"],
                          "pick": bool(e.get("pick")) or store.get(uid, {}).get("pick", False) or e["kind"] == "sports",
                          "free": e.get("free", False)}
    now = datetime.now(timezone.utc)
    store = {k: v for k, v in store.items() if datetime.fromisoformat(v["end"]) > now - KEEP_PAST}
    store_path.write_text(json.dumps(store, indent=1, sort_keys=True))
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    z = lambda iso: datetime.fromisoformat(iso).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # noqa: E731
    for name, label, keep in [("picks", f"{city}: {picks_label}", lambda v: v["pick"]),
                              ("all", f"{city}: everything this week", lambda v: True)]:
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//tour.example.com//{city} events//EN",
                 "CALSCALE:GREGORIAN", "METHOD:PUBLISH", f"X-WR-CALNAME:{label}",
                 f"X-WR-CALDESC:Things to do around {around}. Unofficial; each event links to its source.",
                 "REFRESH-INTERVAL;VALUE=DURATION:PT12H", "X-PUBLISHED-TTL:PT12H"]
        for uid, v in sorted(store.items(), key=lambda kv: kv[1]["start"]):
            if not keep(v):
                continue
            desc = (("Free. " if v["free"] else "") + f"Details: {v['url']}\nSource: {v['source']}\n"
                    f"Unofficial list from {page.split('//')[1].rstrip('/')}")
            lines += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{stamp}", f"DTSTART:{z(v['start'])}",
                      f"DTEND:{z(v['end'])}", f"SUMMARY:{_ics_text(v['title'])}",
                      f"LOCATION:{_ics_text(v['place'] + ', ' + region)}",
                      f"DESCRIPTION:{_ics_text(desc)}", f"URL:{v['url']}", "TRANSP:TRANSPARENT", "END:VEVENT"]
        lines.append("END:VCALENDAR")
        out = out_dir / f"{name}.ics"
        tmp = out.with_suffix(".tmp")
        tmp.write_text("\r\n".join(_fold(x) for x in lines) + "\r\n", encoding="utf-8", newline="")
        tmp.chmod(0o644)
        tmp.replace(out)


def merge_repeats(events: list) -> list:
    """Same title at the same place (a nightly show, a weekly class): one row, the other dates in "also".
    Ticketmaster game and library rows from the team APIs are deduped too (same name + place + time)."""
    out, seen = [], {}
    for e in sorted(events, key=lambda e: e["when"]):
        k = (re.sub(r"\W+", " ", e["title"].lower()).strip(), e["place"].lower())
        if k in seen:
            if e["when"] != seen[k]["when"] and e["when"] not in seen[k]["also"]:
                seen[k]["also"].append(e["when"])
            continue
        seen[k] = e
        out.append(e)
    return out


def main() -> None:
    start, end = window(datetime.now(timezone.utc))
    events, problems = [], []
    for name, fn in [("library", lambda: library(start)), ("hockey", lambda: hockey(start, end)),
                     ("raiders", lambda: espn("football/nfl", "lv", "Raiders", start, end)),
                     ("aces", lambda: espn("basketball/wnba", "lv", "Aces", start, end)),
                     ("shows", lambda: shows(start, end)),
                     ("news", lambda: news_events.for_week("vegas", start, end)[0])]:  # T1095
        try:
            got = fn()
            events += got
            print(f"{name}: {len(got)}", flush=True)
        except Exception as ex:  # one source down never blanks the others
            problems.append(f"{name}: {type(ex).__name__}: {ex}"[:200])
            print("ERROR", problems[-1], flush=True)
    events = [e for e in events if start <= datetime.fromisoformat(e["when"]) < end]
    events.sort(key=lambda e: e["when"])
    events = merge_repeats(events)
    geocode(events)
    for e in events:
        e["cat"], e["area"] = category(e), area(e)
    top = picks(events)
    for e in top:
        e["pick"] = True
    OUT.parent.mkdir(parents=True, exist_ok=True)
    write_calendars(events)
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps({"updated": datetime.now(LV).isoformat(timespec="minutes"),
                               "start": start.isoformat(), "end": end.isoformat(), "events": events,
                               "problems": problems}, indent=1))
    tmp.chmod(0o644)
    tmp.replace(OUT)
    print(f"{datetime.now():%Y-%m-%d %H:%M} wrote {len(events)} events, {len(top)} picks, problems={len(problems)}",
          flush=True)
    if "--no-mail" not in sys.argv:
        mail_jason(events, top, problems, start)


def mail_jason(events: list, top: list, problems: list, start: datetime) -> None:
    from email.message import EmailMessage
    sys.path.insert(0, str(HOME / "learning-src"))
    import weekly_email
    lines = [f"{len(events)} things to do in Las Vegas for the week of {start:%B %-d} are on the map:", PAGE, "",
             "Mom's picks for Friday's letter:"]
    lines += [f"- {datetime.fromisoformat(e['when']):%a %-I:%M %p}: {e['title']} ({e['place']})" for e in top]
    # No news "check by hand" list here (Jason 11-28: "I dont need events from vegas"); Capital has its own mail.
    if problems:
        lines += ["", "Sources that failed this week (the rest still went out):"] + problems
    msg = EmailMessage()
    msg["Subject"] = f"Vegas events ready: {len(events)} for Mom's Friday letter"
    msg["From"] = f"Jason <{weekly_email.GMAIL}>"
    msg["To"] = weekly_email.TO_JASON
    msg.set_content("\n".join(lines))
    weekly_email.smtp_send(msg)
    print("mailed Jason", flush=True)


if __name__ == "__main__":
    main()
