#!/usr/bin/env python3
"""Offline tests for home_cal.py (no network): python3 -m unittest test_home_cal -v
The fetch is faked everywhere; the URL rules, the private-address refusal, the parser and the limits are real."""
import http.client
import json
import socket
import threading
import unittest
from datetime import datetime
from unittest import mock
from zoneinfo import ZoneInfo

import home_cal as hc

NY = ZoneInfo("America/New_York")
NOW = datetime(2026, 11, 24, 7, 0, tzinfo=NY)   # a Tuesday
ICS = """BEGIN:VCALENDAR\r
VERSION:2.0\r
PRODID:-//Proton AG//WebCalendar//EN\r
BEGIN:VEVENT\r
UID:one\r
DTSTART;TZID=America/New_York:20261124T090000\r
DTEND;TZID=America/New_York:20261124T093000\r
SUMMARY:Stand-up\\, team\r
LOCATION:Kitchen\r
BEGIN:VALARM\r
SUMMARY:not an event\r
END:VALARM\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:weekly\r
DTSTART;TZID=America/New_York:20261103T180000\r
DURATION:PT1H\r
RRULE:FREQ=WEEKLY;BYDAY=TU,TH\r
EXDATE;TZID=America/New_York:20261126T180000\r
SUMMARY:Gym\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:weekly\r
RECURRENCE-ID;TZID=America/New_York:20261124T180000\r
DTSTART;TZID=America/New_York:20261124T190000\r
DTEND;TZID=America/New_York:20261124T200000\r
SUMMARY:Gym (late)\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:allday\r
DTSTART;VALUE=DATE:20261127\r
DTEND;VALUE=DATE:20261128\r
SUMMARY:Day off\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:gone\r
DTSTART:20261125T150000Z\r
DTEND:20261125T160000Z\r
STATUS:CANCELLED\r
SUMMARY:Cancelled thing\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:old\r
DTSTART:20251124T150000Z\r
DTEND:20251124T160000Z\r
SUMMARY:Last year\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:long\r
DTSTART:20261124T150000Z\r
DTEND:20261124T160000Z\r
SUMMARY:A very long title that\r
  continues on the next line\r
END:VEVENT\r
END:VCALENDAR\r
"""


class Urls(unittest.TestCase):
    def test_allowed_hosts(self):
        for u in ("https://calendar.proton.me/api/calendar/v1/url/abc/calendar.ics?CacheKey=x&PassphraseKey=y",
                  "https://calendar.google.com/calendar/ical/x%40group.calendar.google.com/private-abc/basic.ics",
                  "webcal://p52-caldav.icloud.com/published/2/abc", "HTTPS://Calendar.Proton.Me:443/x.ics"):
            host, path = hc.check_url(u)
            self.assertTrue(hc.HOSTS.match(host), u)
            self.assertTrue(path.startswith("/"))

    def test_refused(self):
        for u in ("http://calendar.proton.me/x.ics", "https://calendar.proton.me.evil.example/x.ics",
                  "https://evil.example/calendar.proton.me", "https://user:pw@calendar.google.com/x.ics",
                  "https://calendar.google.com:8443/x.ics", "https://127.0.0.1/x.ics", "file:///etc/passwd",
                  "https://p52-caldav.icloud.com.evil.example/x", "https://caldav.icloud.com/x", "", None, 5,
                  "https://calendar.google.com/" + "a" * 3000, "https://calendar.google.com\\@evil.example/",
                  "https://calendar.google.com/x\r\nHost: evil"):
            with self.assertRaises(hc.Refuse, msg=repr(u)):
                hc.check_url(u)

    def test_private_addresses_refused(self):
        for ip in ("10.0.0.5", "127.0.0.1", "192.168.1.86", "169.254.169.254", "100.64.0.10", "::1", "fd00::1"):
            fam = socket.AF_INET6 if ":" in ip else socket.AF_INET
            with mock.patch.object(socket, "getaddrinfo", return_value=[(fam, 1, 6, "", (ip, 443))]):
                with self.assertRaises(hc.Refuse, msg=ip):
                    hc.resolve("calendar.google.com")
        mixed = [(socket.AF_INET, 1, 6, "", ("142.250.80.46", 443)), (socket.AF_INET, 1, 6, "", ("10.0.0.1", 443))]
        with mock.patch.object(socket, "getaddrinfo", return_value=mixed):
            with self.assertRaises(hc.Refuse):
                hc.resolve("calendar.google.com")
        with mock.patch.object(socket, "getaddrinfo", return_value=mixed[:1]):
            self.assertEqual(hc.resolve("calendar.google.com"), "142.250.80.46")


class FakeResp:
    def __init__(self, status, body=b"", loc=None):
        self.status, self._b, self._loc = status, body, loc

    def getheader(self, k):
        return self._loc if k == "Location" else None

    def read(self, n):
        b, self._b = self._b[:n], self._b[n:]
        return b


class Fetch(unittest.TestCase):
    def run_with(self, answers):
        seen = []

        class Conn:
            def __init__(self, host, ip):
                self.host = host

            def request(self, m, path, headers=None):
                seen.append((self.host, path))

            def getresponse(self):
                return answers.pop(0)

            def close(self):
                pass
        with mock.patch.object(hc, "Pinned", Conn), mock.patch.object(hc, "resolve", return_value="142.250.80.46"):
            return hc.fetch("https://calendar.google.com/a.ics"), seen

    def test_ok_and_redirect_checked(self):
        text, seen = self.run_with([FakeResp(302, loc="https://calendar.google.com/b.ics"), FakeResp(200, ICS.encode())])
        self.assertTrue(text.startswith("BEGIN:VCALENDAR"))
        self.assertEqual(seen, [("calendar.google.com", "/a.ics"), ("calendar.google.com", "/b.ics")])
        with self.assertRaises(hc.Refuse):     # a redirect off the allow-list is refused like a first link
            self.run_with([FakeResp(302, loc="https://evil.example/x"), FakeResp(200, ICS.encode())])
        with self.assertRaises(hc.Refuse):
            self.run_with([FakeResp(302, loc="https://calendar.google.com/c")] * 5)

    def test_not_a_calendar_too_big_gone(self):
        with self.assertRaises(hc.Refuse) as e:
            self.run_with([FakeResp(200, b"<html>sign in</html>")])
        self.assertEqual(e.exception.status, 422)
        with mock.patch.object(hc, "MAX_ICS", 100), self.assertRaises(hc.Refuse) as e:
            self.run_with([FakeResp(200, ICS.encode())])
        self.assertEqual(e.exception.status, 413)
        with self.assertRaises(hc.Refuse) as e:
            self.run_with([FakeResp(404)])
        self.assertEqual(e.exception.status, 404)


class Parse(unittest.TestCase):
    def test_upcoming(self):
        ev = hc.upcoming(ICS, "America/New_York", now=NOW, days=8)
        got = [(e["title"], e["start"][:16], e["allDay"]) for e in ev]
        self.assertIn(("Stand-up, team", "2026-11-24T09:00", False), got)
        self.assertIn(("Gym (late)", "2026-11-24T19:00", False), got)          # the override replaces 18:00
        self.assertNotIn(("Gym", "2026-11-24T18:00", False), got)
        self.assertNotIn(("Gym", "2026-11-26T18:00", False), got)              # EXDATE
        self.assertIn(("Gym", "2026-12-01T18:00", False), got)
        self.assertIn(("Day off", "2026-11-27", True), got)
        titles = {e["title"] for e in ev}
        self.assertNotIn("Cancelled thing", titles)
        self.assertNotIn("Last year", titles)
        self.assertNotIn("not an event", titles)
        self.assertIn("A very long title that continues on the next line", titles)
        self.assertEqual(next(e for e in ev if e["title"].startswith("Stand"))["where"], "Kitchen")

    def test_rrules(self):
        s = datetime(2026, 1, 31, 9, 0, tzinfo=NY)
        stop = datetime(2026, 6, 1, tzinfo=NY)
        monthly = [o.date().isoformat() for o in hc.occurrences(s, "FREQ=MONTHLY", stop)]
        self.assertEqual(monthly, ["2026-01-31", "2026-03-31", "2026-05-31"])   # no Feb 31, Apr 31
        self.assertEqual([o.day for o in hc.occurrences(datetime(2026, 1, 13, 9, tzinfo=NY), "FREQ=MONTHLY;BYDAY=2TU;COUNT=3",
                                                         stop)], [13, 10, 10])
        last_fri = [o.day for o in hc.occurrences(datetime(2026, 1, 30, 9, tzinfo=NY), "FREQ=MONTHLY;BYDAY=-1FR", stop)]
        self.assertEqual(last_fri, [30, 27, 27, 24, 29])
        dst = list(hc.occurrences(datetime(2026, 3, 6, 9, tzinfo=NY), "FREQ=DAILY;COUNT=4", stop))
        self.assertTrue(all(o.hour == 9 for o in dst))                          # 9:00 stays 9:00 over the DST change
        until = list(hc.occurrences(s, "FREQ=DAILY;UNTIL=20260202T140000Z", stop))
        self.assertEqual(len(until), 3)
        every2 = [o.isoformat() for o in hc.occurrences(datetime(2026, 1, 1).date(), "FREQ=YEARLY;INTERVAL=2", stop.date()
                                                         .replace(year=2031))]
        self.assertEqual(every2, ["2026-01-01", "2028-01-01", "2030-01-01"])
        self.assertEqual(list(hc.occurrences(s, "FREQ=SECONDLY", stop)), [])   # unsupported: nothing, never a loop

    def test_cpu_caps(self):
        """Audit 2026-11-24 #16: at most MAX_VEVENTS events read; recurrences share one step budget per request."""
        ev = "BEGIN:VEVENT\nDTSTART:20000101T090000Z\nRRULE:FREQ=DAILY\nSUMMARY:x\nEND:VEVENT\n"
        big = "BEGIN:VCALENDAR\n" + ev * (hc.MAX_VEVENTS + 500) + "END:VCALENDAR"
        self.assertEqual(len(hc.events_of(big, NY)), hc.MAX_VEVENTS)
        budget = [5]
        got = list(hc.occurrences(datetime(2026, 1, 1, 9, tzinfo=NY), "FREQ=DAILY", datetime(2027, 1, 1, tzinfo=NY), budget))
        self.assertEqual((len(got), budget[0]), (5, 0))
        with mock.patch.object(hc, "MAX_TOTAL_STEPS", 1000):
            hc.upcoming(big, "America/New_York", now=NOW)   # 2000 x 20000-step events: returns, does not hang

    def test_bad_lines_never_crash(self):
        ev = hc.upcoming("BEGIN:VCALENDAR\nBEGIN:VEVENT\nDTSTART:nonsense\nSUMMARY:x\nEND:VEVENT\nEND:VCALENDAR",
                         "Not/AZone", now=NOW)
        self.assertEqual(ev, [])


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = hc.ThreadingHTTPServer(("127.0.0.1", 0), hc.H)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def post(self, body, headers=None, path="/cal/events"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        h = {"Content-Type": "application/json", "X-Auth-Email": "pat@example.invalid", "X-Home": "1"}
        h.update(headers or {})
        c.request("POST", path, body=b, headers={k: v for k, v in h.items() if v is not None})
        r = c.getresponse()
        out = (r.status, json.loads(r.read() or b"{}"))
        c.close()
        return out

    def setUp(self):
        hc._rate.clear()

    def test_events_and_no_link_echoed(self):
        link = "https://calendar.proton.me/api/calendar/v1/url/SECRETPART/calendar.ics"
        with mock.patch.object(hc, "fetch", return_value=ICS) as f, mock.patch.object(hc, "upcoming", wraps=hc.upcoming):
            st, d = self.post({"url": link, "tz": "America/New_York"})
        self.assertEqual(st, 200)
        f.assert_called_once_with(link)
        self.assertIsInstance(d["events"], list)
        self.assertNotIn("SECRETPART", json.dumps(d))

    def test_guards(self):
        with mock.patch.object(hc, "fetch", return_value=ICS):
            self.assertEqual(self.post({"url": "x"}, {"X-Auth-Email": None})[0], 403)
            self.assertEqual(self.post({"url": "x"}, {"X-Home": None})[0], 403)
            self.assertEqual(self.post(b"x" * 5000)[0], 413)
            self.assertEqual(self.post(b"not json")[0], 400)
            self.assertEqual(self.post({"url": "x"}, path="/cal/other")[0], 404)
        st, d = self.post({"url": "https://evil.example/x.ics"})
        self.assertEqual(st, 400)
        self.assertIn("Proton, Google and Apple", d["error"])

    def test_rate_limit(self):
        with mock.patch.object(hc, "fetch", return_value=ICS):
            codes = [self.post({"url": "https://calendar.google.com/a.ics"})[0] for _ in range(hc.RATE_N + 1)]
        self.assertEqual(codes[:-1], [200] * hc.RATE_N)
        self.assertEqual(codes[-1], 429)

    def test_nothing_printed_with_the_link(self):
        link = "https://calendar.google.com/calendar/ical/PRIVATEBIT/basic.ics"
        with mock.patch.object(hc, "fetch", side_effect=RuntimeError("boom " + link)), \
                mock.patch("builtins.print") as p:
            st, d = self.post({"url": link})
        self.assertEqual(st, 502)
        self.assertNotIn("PRIVATEBIT", " ".join(str(a) for c in p.call_args_list for a in c.args))
        self.assertNotIn("PRIVATEBIT", json.dumps(d))


class Wx(unittest.TestCase):
    """v2.2 GET /wx: weather for the visitor's city, home for LAN/Tailscale/CGNAT; the address is never echoed."""

    @classmethod
    def setUpClass(cls):
        cls.srv = hc.ThreadingHTTPServer(("127.0.0.1", 0), hc.H)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        hc._wx.clear()
        hc._rate.clear()
        import home_geo
        import home_v2
        self.calls = []

        def fc(lat, lon, tz, place, us=True):
            self.calls.append((lat, lon, tz, place, us))
            return {"place": place, "temp": 50, "hours": []}
        self.p = [mock.patch.object(home_v2, "forecast", side_effect=fc),
                  mock.patch.object(home_v2, "home_place", return_value=(42.85, -73.8, "America/New_York", "Clifton Park")),
                  mock.patch.object(home_geo, "city", side_effect=lambda ip: None if home_geo.is_home(ip) else
                                    {"city": "London", "region": "England", "country": "GB", "lat": 51.514, "lon": -0.091})]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()

    def get(self, ip, headers=None):
        h = {"X-Auth-Email": "a@example.invalid", "X-Home": "1", "X-Home-IP": ip}
        for k, v in (headers or {}).items():
            if v is None:
                h.pop(k, None)
            else:
                h[k] = v
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("GET", "/wx", headers=h)
        r = c.getresponse()
        body = r.read().decode()
        c.close()
        return r.status, json.loads(body), body

    def test_city_then_cache(self):
        st, d, raw = self.get("81.2.69.142")
        self.assertEqual((st, d["place"], d["home"], d["unit"]), (200, "London, GB", False, "C"))
        self.assertNotIn("81.2.69.142", raw)
        self.get("81.2.69.143")                                   # same city: from the cache
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][2:], ("auto", "London, GB", False))

    def test_private_tailscale_cgnat_get_home(self):
        for ip in ("192.168.1.100", "100.64.0.13", "100.64.0.14", "127.0.0.1", ""):
            st, d, _ = self.get(ip)
            self.assertEqual((st, d["place"], d["home"], d["unit"]), (200, "Clifton Park", True, "F"), ip)
        self.assertEqual(len(self.calls), 1)                      # one home entry in the cache

    def test_guards(self):
        self.assertEqual(self.get("8.8.8.8", {"X-Auth-Email": None})[0], 403)
        self.assertEqual(self.get("8.8.8.8", {"X-Home": None})[0], 403)

    def test_forecast_down_is_a_plain_error(self):
        import home_v2
        with mock.patch.object(home_v2, "forecast", side_effect=OSError("down")), mock.patch("builtins.print") as p:
            st, d, _ = self.get("81.2.69.142")
        self.assertEqual(st, 502)
        self.assertNotIn("81.2.69.142", " ".join(str(a) for c in p.call_args_list for a in c.args))


if __name__ == "__main__":
    unittest.main()
