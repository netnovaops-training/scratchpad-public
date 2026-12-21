#!/usr/bin/env python3
"""home_cal.py - the stateless calendar proxy behind /home's Calendar card (2026-11-24, Jason: "Proton Calendar ...
each person pastes their calendar's link once").

WHY A PROXY: the page cannot fetch the calendar itself (no calendar host sends CORS headers, and the page's CSP is
connect-src 'self'). So the page POSTs the link here, this fetches it, and answers with the next few days' events.

WHAT IS KEPT: nothing. The link lives only in the person's own browser (localStorage) and arrives in a POST BODY
(never a URL, so no access log holds it). It is used in memory for one fetch and dropped. No log line names it,
nobody's events are cached, nothing is written to disk. log_message() is silenced; the only output is one line per
failure TYPE (no URL, no person).

SSRF RULES (the link is untrusted input):
  - https only (webcal:// is rewritten to https://), no user:password@, port 443 only;
  - host must be exactly calendar.proton.me, calendar.google.com or pNN-caldav.icloud.com (Apple public calendars);
  - every address the host resolves to must be public (ipaddress.is_global), and the connection goes to the address
    that was checked (pinned), so a DNS answer cannot change between the check and the connect;
  - redirects: at most 3, each one checked by the same rules;
  - 8 s per socket step, 15 s in all, 3 MB at most, and the answer must start with BEGIN:VCALENDAR.
LIMITS: body 4 KB; per person 20 requests in 5 minutes (keyed by a hash of X-Auth-Email, which Caddy's forward_auth
sets and a browser cannot forge); at most 4 fetches at once. Requests need the X-Home: 1 header, so another site
cannot make a browser call this (a custom header forces a CORS preflight, which is refused).

ROUTE (Caddy: handle_path /home/* -> reverse_proxy /cal/* 127.0.0.1:8793, loopback only):
  POST /cal/events  {"url": "...", "tz": "America/New_York"}
    -> 200 {"events": [{"title", "start", "end", "allDay", "where"?}], "days": 7, "at": unix}
    -> 4xx/5xx {"error": "plain words for the card"}
v2.2 (2026-11-24): GET /wx = "weather where you are". Caddy adds X-Home-IP: {remote_host} (the real client address:
haproxy sends the PROXY header, Caddy trusts it from 127.0.0.1 only; checked 11-24: 978 global addresses in 2 h of
access log). home_geo.city() turns it into a city from the vendored DB-IP Lite file; LAN, Tailscale, CGNAT and other
non-global addresses get the home weather. The address is used for that one lookup and dropped: never logged, never
a cache key, never in the answer. Weather is cached per CITY (rounded coordinates) for 10 minutes, 300 cities at most.
  GET /wx -> 200 {"place", "home": bool, "temp", "feels", "word", "icon", "wind", "wind_unit", "hi", "lo", "rain",
               "sunrise", "sunset", "hours": [...], "unit": "F"|"C", "at"}   (the day card's shape, in that city's time)
ICS: VEVENT with DTSTART/DTEND/DURATION (TZID, UTC, floating, all-day), RRULE (DAILY, WEEKLY+BYDAY, MONTHLY with
BYMONTHDAY or BYDAY like 2TU/-1FR, YEARLY; INTERVAL, COUNT, UNTIL), EXDATE, RECURRENCE-ID overrides, STATUS:CANCELLED.
  python3 home_cal.py            serve on 127.0.0.1:8793 (home_cal_ensure.sh keeps one copy running)
OUTCOME: test_home_cal.py (offline: URL rules, pinned private-address refusal, redirects, parser, recurrences,
limits, and a real server on a spare port with the fetch faked).
"""
import hashlib
import http.client
import ipaddress
import json
import re
import socket
import ssl
import sys
import threading
import time
import urllib.parse
from collections import deque
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

PORT = 8793
HOSTS = re.compile(r"^(calendar\.proton\.me|calendar\.google\.com|p\d{1,3}-caldav\.icloud\.com)$")
MAX_BODY, MAX_ICS, MAX_URL = 4096, 3 * 1048576, 2048
STEP_S, TOTAL_S, MAX_REDIRECTS = 8, 15, 3
RATE_N, RATE_S = 20, 300
DAYS, MAX_EVENTS, MAX_STEPS = 7, 40, 20000
# Per-request CPU caps (audit 2026-11-24 #16: a hostile 3 MB ICS with many RRULE events burned CPU):
# at most MAX_VEVENTS events are read, and all recurrences of one request share MAX_TOTAL_STEPS steps.
MAX_VEVENTS, MAX_TOTAL_STEPS = 2000, 200000
DEFAULT_TZ = "America/New_York"
_rate = {}                      # sha256(person) -> deque of request times (in memory only)
_rate_lock = threading.Lock()
_slots = threading.BoundedSemaphore(4)
WX_TTL, WX_MAX = 600, 300
_wx = {}                        # city key ("home" or "lat,lon" rounded) -> (expires, weather): never an address
_wx_lock = threading.Lock()
FAHRENHEIT = {"US", "PR", "GU", "VI", "AS", "MP", "LR", "MM", "BS", "KY", "PW", "FM", "MH"}


class Refuse(Exception):
    def __init__(self, status, words):
        super().__init__(words)
        self.status, self.words = status, words


# ------------------------------------------------------------------ the link
def check_url(raw):
    """-> (host, path). Refuse for anything but https://<known calendar host>/... on 443 with no credentials."""
    if not isinstance(raw, str) or not raw.strip() or len(raw) > MAX_URL:
        raise Refuse(400, "That is not a calendar link.")
    raw = raw.strip()
    if raw[:9].lower() == "webcal://":
        raw = "https://" + raw[9:]
    try:
        u = urllib.parse.urlsplit(raw)
        port = u.port
    except ValueError:
        raise Refuse(400, "That is not a calendar link.") from None
    host = (u.hostname or "").lower()
    if u.scheme.lower() != "https" or u.username or u.password or port not in (None, 443) or "\\" in raw:
        raise Refuse(400, "Use the calendar's https sharing link.")
    if not HOSTS.match(host):
        raise Refuse(400, "Only Proton, Google and Apple calendar links work here.")
    path = (u.path or "/") + ("?" + u.query if u.query else "")
    if any(c in path for c in "\r\n\t ") or not path.startswith("/"):
        raise Refuse(400, "That is not a calendar link.")
    return host, path


def resolve(host):
    """The first address of host, after checking that EVERY address it has is public."""
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        raise Refuse(502, "The calendar's server could not be found. Try again later.") from None
    ips = [i[4][0] for i in infos]
    if not ips or not all(ipaddress.ip_address(ip.split("%")[0]).is_global for ip in ips):
        raise Refuse(400, "That calendar link points somewhere this page cannot reach.")
    return ips[0]


class Pinned(http.client.HTTPSConnection):
    """HTTPS to the address resolve() checked, with the certificate checked for the real host name."""

    def __init__(self, host, ip):
        super().__init__(host, 443, timeout=STEP_S, context=ssl.create_default_context())
        self._ip = ip

    def connect(self):
        sock = socket.create_connection((self._ip, 443), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


def fetch(raw):
    """-> the ICS text. Follows at most MAX_REDIRECTS redirects, each checked like the first link."""
    deadline = time.monotonic() + TOTAL_S
    url = raw
    for _ in range(MAX_REDIRECTS + 1):
        host, path = check_url(url)
        conn = Pinned(host, resolve(host))
        try:
            conn.request("GET", path, headers={"User-Agent": "home-cal/1", "Accept": "text/calendar, */*;q=0.5"})
            r = conn.getresponse()
            if r.status in (301, 302, 303, 307, 308) and r.getheader("Location"):
                url = urllib.parse.urljoin(f"https://{host}{path}", r.getheader("Location"))
                continue
            if r.status in (401, 403, 404, 410):
                raise Refuse(404, "That calendar link no longer works. Copy it again from your calendar's sharing settings.")
            if r.status != 200:
                raise Refuse(502, "The calendar's server did not answer properly. Try again later.")
            chunks, size = [], 0
            while True:
                if time.monotonic() > deadline:
                    raise Refuse(504, "The calendar took too long to answer. Try again later.")
                b = r.read(65536)
                if not b:
                    break
                size += len(b)
                if size > MAX_ICS:
                    raise Refuse(413, "That calendar is too big to show here.")
                chunks.append(b)
        except (OSError, http.client.HTTPException):
            raise Refuse(502, "The calendar could not be reached. Try again later.") from None
        finally:
            conn.close()
        text = b"".join(chunks).decode("utf-8", "replace")
        if not text.lstrip("﻿ \r\n").startswith("BEGIN:VCALENDAR"):
            raise Refuse(422, "That link did not return a calendar. Use the ICS (iCal) link.")
        return text
    raise Refuse(502, "The calendar link redirects too many times.")


# ------------------------------------------------------------------ ICS
def unfold(text):
    out = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line[:1] in (" ", "\t") and out:
            out[-1] += line[1:]
        elif line:
            out.append(line)
    return out


def split_prop(line):
    """'DTSTART;TZID="A/B":2026...' -> ("DTSTART", {"TZID": "A/B"}, "2026...")."""
    q, i = False, 0
    for i, ch in enumerate(line):
        if ch == '"':
            q = not q
        elif ch == ":" and not q:
            break
    else:
        return line.upper(), {}, ""
    head, value = line[:i], line[i + 1:]
    parts = head.split(";")
    params = {}
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            params[k.upper()] = v.strip('"')
    return parts[0].upper(), params, value


def text_value(v):
    return re.sub(r"\\([\\;,nN])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), v).strip()


def zone(name, fallback):
    try:
        return ZoneInfo(name) if name else fallback
    except (ValueError, KeyError, OSError):
        return fallback


def parse_dt(value, params, tz):
    """-> date (all-day) or an aware datetime."""
    v = value.strip()
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", v):
        return date(int(v[:4]), int(v[4:6]), int(v[6:8]))
    m = re.fullmatch(r"(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)?(Z?)", v)
    if not m:
        raise ValueError("bad date")
    d = datetime(*(int(x) for x in m.groups()[:5]), int(m.group(6) or 0))
    if m.group(7):
        return d.replace(tzinfo=timezone.utc)
    return d.replace(tzinfo=zone(params.get("TZID"), tz))


def parse_duration(v):
    m = re.fullmatch(r"([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", v.strip())
    if not m:
        return None
    w, d, h, mi, s = (int(x or 0) for x in m.groups()[1:])
    td = timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s)
    return -td if m.group(1) == "-" else td


def events_of(text, tz):
    """VEVENT blocks -> list of dicts with the raw properties we use (VALARM and other sub-blocks skipped)."""
    evs, cur, depth = [], None, 0
    for line in unfold(text):
        name, params, value = split_prop(line)
        if name == "BEGIN" and value.upper() == "VEVENT" and cur is None:
            cur, depth = {"EXDATE": []}, 0
        elif cur is None:
            continue
        elif name == "BEGIN":
            depth += 1
        elif name == "END" and depth:
            depth -= 1
        elif name == "END" and value.upper() == "VEVENT":
            evs.append(cur)
            cur = None
            if len(evs) >= MAX_VEVENTS:     # audit #16: the rest of a huge calendar is ignored
                break
        elif depth == 0:
            try:
                if name in ("DTSTART", "DTEND", "RECURRENCE-ID"):
                    cur[name] = parse_dt(value, params, tz)
                elif name == "EXDATE":
                    cur["EXDATE"] += [parse_dt(x, params, tz) for x in value.split(",") if x.strip()]
                elif name in ("SUMMARY", "LOCATION", "UID", "STATUS", "RRULE", "DURATION"):
                    cur[name] = value
            except (ValueError, OverflowError):
                cur["_bad"] = True
    return evs


WD = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


def _nth_weekday(y, m, wd, n):
    first = date(y, m, 1)
    if n > 0:
        d = first + timedelta(days=(wd - first.weekday()) % 7 + 7 * (n - 1))
    else:
        nxt = date(y + (m == 12), m % 12 + 1, 1)
        last = nxt - timedelta(days=1)
        d = last - timedelta(days=(last.weekday() - wd) % 7 + 7 * (-n - 1))
    return d if d.month == m else None


def occurrences(start, rule, stop, budget=None):
    """Start times of a recurring event, in order, from start until stop (same type as start). The wall-clock time
    is kept in the event's own zone, so 9:00 stays 9:00 across a DST change.
    budget: optional one-item list, the steps left for the whole request; each step uses one, and at 0 it stops."""
    r = dict(p.split("=", 1) for p in rule.upper().split(";") if "=" in p)
    freq, interval = r.get("FREQ"), max(1, int(r.get("INTERVAL", "1") or 1))
    count = int(r["COUNT"]) if r.get("COUNT", "").isdigit() else None
    allday = not isinstance(start, datetime)
    tz = None if allday else start.tzinfo
    until = None
    if r.get("UNTIL"):
        try:
            until = parse_dt(r["UNTIL"], {}, tz or timezone.utc)
        except ValueError:
            until = None
    base = datetime.combine(start, datetime.min.time()) if allday else start.replace(tzinfo=None)
    tod = base - datetime.combine(base.date(), datetime.min.time())

    def out(day):
        d = datetime.combine(day, datetime.min.time()) + tod
        return d.date() if allday else d.replace(tzinfo=tz)

    def later(a, b):   # compare date/datetime safely
        if isinstance(a, datetime) != isinstance(b, datetime):
            a = a if isinstance(a, datetime) else datetime.combine(a, datetime.min.time(), tzinfo=timezone.utc)
            b = b if isinstance(b, datetime) else datetime.combine(b, datetime.min.time(), tzinfo=timezone.utc)
        return a > b

    byday = [x for x in r.get("BYDAY", "").split(",") if x]
    n = 0
    for k in range(MAX_STEPS):
        if budget is not None:
            if budget[0] <= 0:
                return
            budget[0] -= 1
        days = []
        if freq == "DAILY":
            days = [base.date() + timedelta(days=k * interval)]
        elif freq == "WEEKLY":
            wk = base.date() - timedelta(days=base.weekday()) + timedelta(weeks=k * interval)
            wds = sorted({WD.index(x[-2:]) for x in byday if x[-2:] in WD}) or [base.weekday()]
            days = [wk + timedelta(days=w) for w in wds]
        elif freq in ("MONTHLY", "YEARLY"):
            months = k * interval * (12 if freq == "YEARLY" else 1)
            y, m = base.year + (base.month - 1 + months) // 12, (base.month - 1 + months) % 12 + 1
            if freq == "MONTHLY" and byday:
                for x in byday:
                    mm = re.fullmatch(r"([+-]?\d)?(MO|TU|WE|TH|FR|SA|SU)", x)
                    if mm and mm.group(1):
                        d = _nth_weekday(y, m, WD.index(mm.group(2)), int(mm.group(1)))
                        days += [d] if d else []
            else:
                mdays = [int(x) for x in r.get("BYMONTHDAY", "").split(",") if x.lstrip("-").isdigit()] \
                    if freq == "MONTHLY" else []
                for md in mdays or [base.day]:
                    try:
                        days.append(date(y, m, md) if md > 0 else _nth_last_day(y, m, md))
                    except ValueError:
                        pass            # Feb 30, Feb 29 in a common year: no instance that period
            days.sort()
        else:
            return
        for day in days:
            if day < base.date():
                continue
            o = out(day)
            if later(o, stop) or (until is not None and later(o, until)):
                return
            n += 1
            if count is not None and n > count:
                return
            yield o


def _nth_last_day(y, m, md):
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    return nxt + timedelta(days=md)


def _key(x):
    """A comparable instant for a date or a datetime (dates as UTC midnight)."""
    return x.timestamp() if isinstance(x, datetime) else datetime.combine(x, datetime.min.time(), tzinfo=timezone.utc).timestamp()


def upcoming(text, tz_name, now=None, days=DAYS):
    """ICS text -> the events that touch [today 00:00, +days) in the viewer's zone, soonest first, at most 40."""
    tz = zone(tz_name, ZoneInfo(DEFAULT_TZ))
    now = now or datetime.now(tz)
    w0 = datetime.combine(now.astimezone(tz).date(), datetime.min.time(), tzinfo=tz)
    w1 = w0 + timedelta(days=days)
    evs = [e for e in events_of(text, tz) if "DTSTART" in e and not e.get("_bad")]
    moved = {}            # (uid, instant) -> True: instances replaced by a RECURRENCE-ID override
    for e in evs:
        if "RECURRENCE-ID" in e:
            moved[(e.get("UID"), _key(e["RECURRENCE-ID"]))] = True
    out = []
    budget = [MAX_TOTAL_STEPS]   # shared by every recurring event of this request (audit #16)
    for e in evs:
        if (e.get("STATUS") or "").upper() == "CANCELLED":
            continue
        s = e["DTSTART"]
        allday = not isinstance(s, datetime)
        if "DTEND" in e and type(e["DTEND"]) is type(s):
            length = e["DTEND"] - s
        else:
            length = parse_duration(e.get("DURATION", "")) or (timedelta(days=1) if allday else timedelta(0))
        starts = [s]
        if e.get("RRULE") and "RECURRENCE-ID" not in e:
            stop = w1.date() if allday else w1
            ex = {_key(x) for x in e["EXDATE"]}
            starts = [o for o in occurrences(s, e["RRULE"], stop, budget)
                      if _key(o) not in ex and (e.get("UID"), _key(o)) not in moved]
        for o in starts:
            end = o + length
            if allday:
                inside = end > w0.date() and o < w1.date()
            else:   # overlaps the window; a zero-length event counts when it starts inside it
                inside = _key(o) < w1.timestamp() and (_key(end) > w0.timestamp() or _key(o) >= w0.timestamp())
            if not inside:
                continue
            ev = {"title": text_value(e.get("SUMMARY", ""))[:120] or "Busy", "allDay": allday,
                  "start": o.isoformat(), "end": end.isoformat()}
            if e.get("LOCATION"):
                ev["where"] = text_value(e["LOCATION"])[:80]
            out.append((_key(o), ev))
    out.sort(key=lambda x: (x[0], x[1]["title"]))
    return [ev for _, ev in out[:MAX_EVENTS]]


# ------------------------------------------------------------------ the server
def rate_ok(person, now=None):
    now = time.time() if now is None else now
    k = hashlib.sha256(person.encode()).hexdigest()
    with _rate_lock:
        q = _rate.setdefault(k, deque())
        while q and now - q[0] > RATE_S:
            q.popleft()
        if len(q) >= RATE_N:
            return False
        q.append(now)
        if len(_rate) > 500:                     # forget idle people (memory stays small)
            for kk in [kk for kk, qq in _rate.items() if not qq or now - qq[-1] > RATE_S]:
                _rate.pop(kk, None)
        return True


def say(what):
    """One line per failure type; never a URL or a person."""
    print(time.strftime("%Y-%m-%d %H:%M:%S"), "home_cal", what, flush=True)


def wx_for(ip):
    """Weather for the city of ip (home when the address says nothing). ip is not kept past the lookup."""
    import home_geo   # local imports: the calendar part keeps working if either file is missing
    import home_v2
    place = home_geo.city(ip)
    ip = None
    if place is None:
        lat, lon, tz, name = home_v2.home_place()
        key, us, home = "home", True, True
    else:
        lat, lon, tz = place["lat"], place["lon"], "auto"
        name = (place.get("city") or place.get("region") or place.get("country") or "Your area").split(" (")[0]
        if place.get("region") and place.get("country") == "US":
            name = f"{name}, {place['region']}"
        elif place.get("country") and place.get("country") != "US":
            name = f"{name}, {place['country']}"
        key, us, home = f"{lat:.2f},{lon:.2f}", place.get("country") in FAHRENHEIT, False
    now = time.time()
    with _wx_lock:
        hit = _wx.get(key)
        if hit and hit[0] > now:
            return hit[1]
    try:
        w = home_v2.forecast(lat, lon, tz, name, us)
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        raise Refuse(502, "The forecast is not available right now.") from None
    w = {**w, "home": home, "unit": "F" if us else "C", "at": int(now)}
    with _wx_lock:
        if len(_wx) >= WX_MAX:                    # drop the entries that expire first
            for k in sorted(_wx, key=lambda k: _wx[k][0])[:WX_MAX // 3]:
                _wx.pop(k, None)
        _wx[key] = (now + WX_TTL, w)
    return w


class H(BaseHTTPRequestHandler):
    server_version, sys_version = "home-cal", ""
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):   # no access log: a request line never holds the link anyway, but keep it silent
        pass

    def reply(self, status, data):
        body = json.dumps(data, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store, private")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/wx":
            return self.reply(405, {"error": "Use POST."})
        try:
            person = (self.headers.get("X-Auth-Email") or "").strip().lower()
            if not person:
                raise Refuse(403, "Sign in first.")
            if self.headers.get("X-Home") != "1":
                raise Refuse(403, "Not allowed.")
            if not rate_ok("wx:" + person):
                raise Refuse(429, "Too many refreshes. Try again in a few minutes.")
            self.reply(200, wx_for(self.headers.get("X-Home-IP") or ""))
        except Refuse as r:
            self.reply(r.status, {"error": r.words})
        except Exception as ex:  # noqa: BLE001 - one plain line, never the address
            say(f"wx failed: {type(ex).__name__}")
            self.reply(502, {"error": "The forecast is not available right now."})

    def do_POST(self):
        try:
            self.reply(200, self.handle_events())
        except Refuse as r:
            self.reply(r.status, {"error": r.words})
        except Exception as ex:  # noqa: BLE001 - an unexpected failure is one plain line, never a traceback
            say(f"failed: {type(ex).__name__}")
            self.reply(502, {"error": "Could not read that calendar. Try again later."})

    def handle_events(self):
        if self.path != "/cal/events":
            raise Refuse(404, "Not here.")
        person = (self.headers.get("X-Auth-Email") or "").strip().lower()
        if not person:
            raise Refuse(403, "Sign in first.")
        if self.headers.get("X-Home") != "1":
            raise Refuse(403, "Not allowed.")
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = -1
        if n <= 0 or n > MAX_BODY:
            raise Refuse(413, "That request is too big.")
        try:
            body = json.loads(self.rfile.read(n))
        except ValueError:
            raise Refuse(400, "That is not a calendar link.") from None
        if not isinstance(body, dict):
            raise Refuse(400, "That is not a calendar link.")
        tz = body.get("tz") if isinstance(body.get("tz"), str) and len(body["tz"]) < 64 else DEFAULT_TZ
        if not rate_ok(person):
            raise Refuse(429, "Too many refreshes. Try again in a few minutes.")
        if not _slots.acquire(timeout=2):
            raise Refuse(503, "Busy. Try again in a minute.")
        try:
            text = fetch(body.get("url"))
        finally:
            _slots.release()
        body = None                               # the link is not kept past this point
        return {"events": upcoming(text, tz), "days": DAYS, "at": int(time.time())}


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    srv.daemon_threads = True
    say(f"listening on 127.0.0.1:{PORT}")
    srv.serve_forever()


if __name__ == "__main__":
    sys.exit(main())
