#!/usr/bin/env python3
"""patch_imgoing.py PATH -- add the I'm Going Calendar source (albany.org + discoverHometown.com) to capital_events.py.

2026-11-29, Jason sent albany.org/events-calendar, discoverHometown.com/events and an Eventbrite search page.
Both tourism calendars are the I'm Going Calendar widget with a public JSON visitor API (found by watching the
albany.org page's own requests in Playwright; discoverHometown.com names its client in imgoingcalendar-wrapper
route="/HometownNY/events"). Eventbrite is not scraped: its terms forbid it and its public search API is gone;
the Hometown feed already carries many Eventbrite listings. Every replace is checked.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")

FN = r'''IMGOING = [("AlbanyCoNY", "Discover Albany calendar", "https://www.albany.org/events-calendar/"),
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


'''


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)


rep("def espn(league: str, team: str, label: str, start: datetime, end: datetime) -> list:",
    FN + "def espn(league: str, team: str, label: str, start: datetime, end: datetime) -> list:")
rep('    jobs += [("news", lambda:',
    '    jobs += [(c[1], (lambda c: lambda: imgoing(*c, start, end))(c)) for c in IMGOING]  # 2026-11-29\n'
    '    jobs += [("news", lambda:')
rep('        if e["place"] in ARENAS:',
    '        if "lat" in e:  # the source already gave a point (I\'m Going Calendar)\n'
    '            e.pop("_geo", None)\n'
    '            continue\n'
    '        if e["place"] in ARENAS:')
p.write_text(s, encoding="utf-8")
print("patched", p)
