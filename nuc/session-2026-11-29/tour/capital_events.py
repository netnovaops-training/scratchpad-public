#!/usr/bin/env python3
"""capital_events.py - T1101 (2026-11-28): this week's things to do in the Capital District (Albany, Troy, Hometown).

Twin of vegas_events.py. Cron runs this Wednesday 11:05 (NUC time, New York). It writes
~/nuc-homelab/web/public/tour/capital/events.json plus picks.ics / all.ics, which the public page
tour.example.com/capital/ reads. Window: the Friday after the run through the Thursday after that.
Emails Jason the Capital week (his own city; the Vegas email is only about Mom's letter, 2026-11-28).

Sources, all free and keyless (checked 2026-11-28 from the NUC):
  - Albany, Troy, Hometown County and Bethlehem public libraries. All four use LibraryCalendar (LibraryMarket);
    each has a public JSON feed at <host>.librarycalendar.com/events/feed/json (whole calendar, ~1 year ahead).
    Kept: adult / older-adult / everyone events. Dropped: kids-only, storytime, ESL/literacy classes, one-on-one
    help, room bookings, virtual-only. NOTE: scpl.libcal.com is NOT Hometown (it is Sampson-Clinton, NC).
  - Home games from ESPN team schedules (site.api.espn.com): Siena and UAlbany basketball (men and women),
    RPI and Union men's hockey. Home = the team's ESPN id is the home competitor.
  NOT YET: Albany FireWolves (NLL has no clean public schedule API; checked 2026-11-28), ValleyCats (summer
  only), concerts/theater at MVP Arena, Palace, Proctors, Egg (need the Ticketmaster key, same as Vegas).
Helpers (category, picks, merge_repeats, calendars) come from vegas_events.py so both pages behave the same;
areas come from osm_places.py so events and places use the same part-of-town names.

    python3 capital_events.py           pull, write events.json + calendars, email Jason (Capital only)
    python3 capital_events.py --no-mail pull and write only
"""
import html
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HOME = Path.home()
sys.path.insert(0, str(HOME / "learning-src"))
import osm_places  # noqa: E402
import news_events  # noqa: E402
import vegas_events as v  # noqa: E402

OUT = HOME / "nuc-homelab/web/public/tour/capital/events.json"
GEO = HOME / "learning-src/capital_geo.json"
STORE = HOME / "learning-src/capital_cal_store.json"
PAGE = "https://tour.example.com/capital/"
NY = ZoneInfo("America/New_York")
AREAS = osm_places.CITIES["capital"]["areas"]

# (feed host, library name, county for geocoding, word that makes a bare branch name findable)
LIBS = [("albany", "Albany Public Library", "Albany", "Branch, Albany Public Library"),
        ("troyny", "Troy Public Library", "Rensselaer", "Troy Public Library"),
        ("Hometown", "Hometown County Public Library", "Hometown", ""),
        ("bethlehem", "Bethlehem Public Library", "Albany", "")]
GROWN = {"Adults", "Adult", "Older Adults", "Seniors", "Everyone", "All Ages", "Families"}
OLDER = {"Older Adults", "Seniors"}
SKIP_TYPES = {"Storytime", "English as a New Language", "Adult Literacy", "One-on-One Instruction", "Library Meeting",
              "Meeting", "Growing Readers", "Virtual", "Virtual/Online"}
SKIP_TITLE = re.compile(r"\bESL\b|\bBOCES\b|English Conversation|English Language|Citizenship|storytime|toddler|"
                        r"baby|babies|\bteens?\b|tween|homework|closed|cancel+ed|tutor|office hours|book a librarian|"
                        r"tech help|computer help|notary|tax help|fidget", re.I)  # services, not outings
NOT_PLACE = re.compile(r"virtual|online", re.I)
ARENAS = {  # ESPN venue names Nominatim misses as written (Messa Rink seen missing 2026-11-28);
    # positions looked up by hand on Nominatim 2026-11-28
    "MVP Arena": (42.6486, -73.7547), "Houston Field House": (42.7321, -73.6695),
    "Messa Rink at Achilles Center": (42.8180, -73.9249), "Broadview Center": (42.6822, -73.8283)}
# ESPN: (league path, team id, short name)
TEAMS = [("basketball/mens-college-basketball", "2561", "Siena men's basketball"),
         ("basketball/womens-college-basketball", "2561", "Siena women's basketball"),
         ("basketball/mens-college-basketball", "399", "UAlbany men's basketball"),
         ("basketball/womens-college-basketball", "399", "UAlbany women's basketball"),
         ("hockey/mens-college-hockey", "2528", "RPI hockey"),
         ("hockey/mens-college-hockey", "2785", "Union hockey")]


def window(now: datetime) -> tuple:
    """Next Friday 00:00 through the Thursday after it, New York time (today counts if it is Friday)."""
    d = now.astimezone(NY).date()
    fri = d if d.weekday() == 4 else d + timedelta(days=(4 - d.weekday()) % 7)
    start = datetime(fri.year, fri.month, fri.day, tzinfo=NY)
    return start, start + timedelta(days=7)


def _vals(x) -> list:
    """LibraryCalendar gives {id: name} dicts, or [] when empty."""
    return list(x.values()) if isinstance(x, dict) else []


def library(host: str, name: str, county: str, suffix: str, start: datetime, end: datetime) -> list:
    data = json.loads(v.get(f"https://{host}.librarycalendar.com/events/feed/json"))
    out = []
    for x in data:
        if not x.get("public") or not x.get("published") or x.get("moderation_state") != "published":
            continue
        title = html.unescape(x.get("title") or "").strip()
        ages, types = set(_vals(x.get("age_group"))), _vals(x.get("program_type"))
        branch = (_vals(x.get("branch")) or [name])[0]
        if not title or not (ages & GROWN) or SKIP_TITLE.search(title) or set(types) & SKIP_TYPES \
                or NOT_PLACE.search(branch) or v.NOT_ENGLISH.search(title):
            continue
        when = datetime.strptime(x["start_date"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=NY)
        if not (start <= when < end):
            continue
        try:
            fin = datetime.strptime(x["end_date"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=NY)
        except (KeyError, TypeError, ValueError):
            fin = when + timedelta(hours=1)
        place = branch if name.split()[0] in branch or "Library" in branch else f"{name}, {branch}"
        if re.search(r"off ?site|outreach|all locations", branch, re.I):
            place = name
        out.append({"title": title, "when": when.isoformat(), "end": max(fin, when).isoformat(), "place": place,
                    "kind": "library", "tags": types, "senior": bool(ages & OLDER), "free": True, "also": [],
                    "url": x.get("url", ""), "source": name,
                    "_geo": [f"{branch} {suffix}".strip() + f", {county} County, New York", f"{name}, {county} County, New York"]})
    return out


IMGOING = [("AlbanyCoNY", "Discover Albany calendar", "https://www.albany.org/events-calendar/"),
           ("HometownNY", "Discover Hometown calendar", "https://www.discoverHometown.com/events/")]


def imgoing(client: str, name: str, page: str, start: datetime, end: datetime) -> list:
    """Tourism calendars (albany.org, discoverHometown.com) through the I'm Going Calendar visitor API:
    api.imgoingcalendar.com/api/visitors/<client>/events gives venue, address, lat/lng and every date of an event.
    100 a page, 2 s apart (discoverHometown.com robots.txt asks Crawl-delay 2), at most 10 pages. Each date
    inside the week is one event; runs longer than 2 days (gallery shows) are left to the always-on lists.
    OUTCOME 2026-11-29: 213 Albany + 152 Hometown listings on the first read."""
    out, pg = [], 1
    while pg <= 10:
        rows = json.loads(v.get(f"https://api.imgoingcalendar.com/api/visitors/{client}/events",
                                {"page": pg, "limit": 100, "category": "All"}))
        if not rows:
            break
        for x in rows:
            if x.get("isCancelled") or x.get("isRemoved") or x.get("isBlocked") or x.get("isApproved") is False:
                continue
            title = html.unescape(x.get("name") or x.get("title") or "").strip()
            addr = x.get("address") or {}
            link = next((u for u in (x.get("eventLink"), x.get("ticketUri"), x.get("hostLink"))
                         if u and re.match(r"https?://", u)), page)
            text = f"{title} {x.get('description') or ''}"
            for t in x.get("eventTimes") or [{"startTime": x.get("startTime"), "endTime": x.get("endTime")}]:
                try:
                    when = datetime.fromisoformat(t["startTime"].replace("Z", "+00:00")).astimezone(NY)
                    fin = datetime.fromisoformat((t.get("endTime") or t["startTime"]).replace("Z", "+00:00")).astimezone(NY)
                except (KeyError, TypeError, ValueError, AttributeError):
                    continue
                if not (start <= when < end) or fin - when > timedelta(days=2):
                    continue
                e = {"title": title, "when": when.isoformat(), "end": max(fin, when).isoformat(),
                     "place": x.get("venue") or addr.get("address", "").replace(", USA", ""),
                     "kind": "calendar", "tags": [],
                     "senior": bool(re.search(r"senior|older adult|55\+|60\+", text, re.I)),
                     "free": bool(re.search(r"\bfree\b", text, re.I)) and not re.search(r"\$\d", text),
                     "also": [], "url": link, "source": name}
                if addr.get("lat") is not None:
                    e["lat"], e["lon"] = round(addr["lat"], 5), round(addr["lng"], 5)
                else:
                    e["_geo"] = [f"{e['place']}, Capital District, New York"]
                out.append(e)
        pg += 1
        time.sleep(2)
    return out


def espn(league: str, team: str, label: str, start: datetime, end: datetime) -> list:
    d = json.loads(v.get(f"https://site.api.espn.com/apis/site/v2/sports/{league}/teams/{team}/schedule"))
    out = []
    for ev in d.get("events", []):
        when = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(NY)
        comp = (ev.get("competitions") or [{}])[0]
        home = [t for t in comp.get("competitors", []) if t.get("homeAway") == "home"]
        away = [t for t in comp.get("competitors", []) if t.get("homeAway") == "away"]
        if not home or str(home[0].get("id")) != team or not (start <= when < end):
            continue
        opp = away[0].get("team", {}).get("shortDisplayName", "") if away else ""
        venue = comp.get("venue", {})
        city = venue.get("address", {}).get("city", "")
        out.append({"title": f"{label} vs. {opp}", "when": when.isoformat(), "place": venue.get("fullName", ""),
                    "kind": "sports", "tags": [label], "senior": False, "free": False, "also": [],
                    "url": (ev.get("links") or [{}])[0].get("href", ""), "source": "ESPN schedule",
                    "_geo": [f"{venue.get('fullName', '')}, {city}, New York"]})
    return out


def geocode(events: list) -> None:
    """Nominatim, 1 request a second, cached in capital_geo.json; tries each query in e["_geo"] in turn
    (a branch first, then the main library) so a pin is never lost just because a branch name is vague."""
    cache = json.loads(GEO.read_text()) if GEO.exists() else {}
    for e in events:
        if "lat" in e:  # the source already gave a point (I'm Going Calendar)
            e.pop("_geo", None)
            continue
        if e["place"] in ARENAS:
            e.pop("_geo", None)
            e["lat"], e["lon"] = ARENAS[e["place"]]
            continue
        for q in e.pop("_geo", []):
            if q not in cache:
                time.sleep(1.1)
                try:
                    r = json.loads(v.get("https://nominatim.openstreetmap.org/search",
                                         {"q": q, "format": "json", "limit": 1, "countrycodes": "us"}))
                    cache[q] = [float(r[0]["lat"]), float(r[0]["lon"])] if r else None
                except Exception as ex:  # a miss only leaves the pin off the map
                    print("geocode failed:", q, type(ex).__name__, flush=True)
                    continue
            if cache.get(q):
                e["lat"], e["lon"] = cache[q]
                break
    GEO.write_text(json.dumps(cache, indent=1, sort_keys=True))


def area(e: dict) -> str:
    if "lat" not in e:
        return "Other places"
    return min(AREAS, key=lambda k: v.miles((e["lat"], e["lon"]), AREAS[k]))


def score(e: dict) -> int:
    """Picks for the Capital page: outings first (comedy, shows, games), then senior-friendly.
    Replaces vegas_events.score (Mom's Vegas weights) for this run only; v.picks looks it up by name."""
    t = e["title"].lower()
    s = {"Comedy": 6, "Music": 3, "Theater": 3, "Dance": 3, "Festivities": 3, "Sports": 3, "Attractions": 2,
         "Food": 2}.get(e.get("cat"), 0)
    return s + 4 * bool(re.search(r"veteran|military", t)) + e["senior"] \
        + bool(re.search(r"concert|perform|author|lecture", t))


def main() -> None:
    start, end = window(datetime.now(timezone.utc))
    events, problems = [], []
    jobs = [(host, (lambda a: lambda: library(*a, start, end))(lib)) for lib in LIBS for host in [lib[0]]]
    jobs += [(lab, (lambda t: lambda: espn(*t, start, end))(t)) for t in TEAMS for lab in [t[2]]]
    jobs += [(c[1], (lambda c: lambda: imgoing(*c, start, end))(c)) for c in IMGOING]  # 2026-11-29
    jobs += [("news", lambda: [{**e, "_geo": [f"{e['place']}, Capital District, New York"]}
                               for e in news_events.for_week("capital", start, end)[0]])]  # T1095
    for name, fn in jobs:
        try:
            got = fn()
            events += got
            print(f"{name}: {len(got)}", flush=True)
        except Exception as ex:  # one source down never blanks the others
            problems.append(f"{name}: {type(ex).__name__}: {ex}"[:200])
            print("ERROR", problems[-1], flush=True)
    events.sort(key=lambda e: e["when"])
    geo = {id(e): e.get("_geo") for e in events}
    events = v.merge_repeats(events)
    for e in events:  # merge_repeats keeps the first copy, which still carries its own _geo
        e.setdefault("_geo", geo.get(id(e)) or [])
    geocode(events)
    for e in events:
        e["cat"], e["area"] = v.category(e), area(e)
    for e in events:  # feed text is untrusted: the page escapes it, but only http(s) links may reach an href
        if not re.match(r"https?://", e.get("url") or ""):
            e["url"] = PAGE
    v.score = score
    top = v.picks(events)
    for e in top:
        e["pick"] = True
    OUT.parent.mkdir(parents=True, exist_ok=True)
    v.write_calendars(events, out_dir=OUT.parent, store_path=STORE, city="Capital District",
                      region="Capital District, NY", page=PAGE, picks_label="picks", around="the Capital District")
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps({"updated": datetime.now(NY).isoformat(timespec="minutes"),
                               "start": start.isoformat(), "end": end.isoformat(), "events": events,
                               "problems": problems}, indent=1))
    tmp.chmod(0o644)
    tmp.replace(OUT)
    print(f"{datetime.now():%Y-%m-%d %H:%M} wrote {len(events)} events, {len(top)} picks, problems={len(problems)}",
          flush=True)
    if "--no-mail" not in sys.argv:
        mail_jason(events, top, problems, start, end)


def mail_jason(events: list, top: list, problems: list, start: datetime, end: datetime) -> None:
    """Jason's own Wednesday email (2026-11-28: he lives here; Vegas mail is about Mom's letter only):
    how many events, the picks, and Capital news stories that name a date this week but need a human look."""
    from email.message import EmailMessage
    import weekly_email
    lines = [f"{len(events)} things to do in the Capital District for the week of {start:%B %-d}:", PAGE, "", "Picks:"]
    lines += [f"- {datetime.fromisoformat(e['when']):%a %-I:%M %p}: {e['title']} ({e['place']})" for e in top]
    _, unclear = news_events.for_week("capital", start, end)
    if unclear:
        lines += ["", "News stories to check by hand (not on the page):"]
        lines += [f"- {u['title']} ({u['reason']}) {u['url']}" for u in unclear[:15]]
    if problems:
        lines += ["", "Sources that failed this week (the rest still went out):"] + problems
    msg = EmailMessage()
    msg["Subject"] = f"Capital District events ready: {len(events)} this week"
    msg["From"] = f"Jason <{weekly_email.GMAIL}>"
    msg["To"] = weekly_email.TO_JASON
    msg.set_content(chr(10).join(lines))
    weekly_email.smtp_send(msg)
    print("mailed Jason", flush=True)


if __name__ == "__main__":
    main()
