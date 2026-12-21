#!/usr/bin/env python3
"""Sandbox server for /home v2: 127.0.0.1 only, never a public port.
  python3 serve.py [--port 8799] [--real DIR]
/<who>/            the page (index.html, home.css, home.js, fonts/) from the home-v2 folder
/<who>/me.json     fixtures/<who>21.json if present (v2.1: a real generator dry run), else fixtures/<who>.json
                   ("at" is set to now so the page says "Updated just now")
/demo/me.json      the owner file with a failing CPU fan (meteor) and the DJ live (the city dances)
/<who>/net.json    owner/demo: fake 5-second traffic that moves; family/guest: 403 (as Caddy answers live)
POST /<who>/cal/events   a fake of home_cal.py: the same host rules and X-Home check, three made-up events
/real/me.json      with --real DIR: the first *.json in DIR whose role is "owner" (a generator dry run)
v2.2: fixtures/<who>22.json first; /aurora/ and /ember/ = the family file in those themes; GET /<who>/wx = a fake of
home_cal.py's weather-where-you-are (jason, demo: a visitor city; everyone else: home).
Every answer carries the strict CSP the live /home should get, so a CSP break shows up here first."""
import json
import math
import re
import sys
import time
from datetime import datetime, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures"
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8799
REAL = Path(sys.argv[sys.argv.index("--real") + 1]) if "--real" in sys.argv else None
STATIC = {"index.html", "home.css", "home.js"}
WHO = ("jason", "family", "guest", "real", "demo", "aurora", "ember")
HOSTS = re.compile(r"^https://(calendar\.proton\.me|calendar\.google\.com|p\d{1,3}-caldav\.icloud\.com)/", re.I)


def me_doc(who):
    base = {"demo": "jason", "aurora": "family", "ember": "family"}.get(who, who)
    f = FIX / f"{base}22.json"
    if not f.exists():
        f = FIX / f"{base}21.json"
    if not f.exists():
        f = FIX / f"{who}.json"
    if not f.exists():
        return None
    d = json.loads(f.read_text(encoding="utf-8"))
    d["at"] = int(time.time())
    for c in d.get("cards", []):
        if c.get("updated"):
            c["updated"] = d["at"]
    if who in ("aurora", "ember"):
        d["theme"] = who
    if who == "demo":
        d["city"] = {"live": True, "bps": 4_000_000}
        for c in d["cards"]:
            if c["kind"] == "fans":
                for it in c["items"]:
                    if it["label"] == "CPU fan":
                        it.update(value=0, status="warn", word="no reading", crash=True)
    return d


def fake_events():
    now = datetime.now().astimezone()
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    t = lambda d, h, m=0: (day + timedelta(days=d, hours=h, minutes=m)).isoformat()  # noqa: E731
    return [{"title": "Stand-up", "allDay": False, "start": t(0, 9), "end": t(0, 9, 30), "where": "Kitchen table"},
            {"title": "Gym", "allDay": False, "start": t(0, 18), "end": t(0, 19)},
            {"title": "Day off", "allDay": True, "start": (day + timedelta(days=1)).date().isoformat(),
             "end": (day + timedelta(days=2)).date().isoformat()}]


class H(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_bytes(self, body, ctype, status=200):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data, status=200):
        self.send_bytes(json.dumps(data).encode(), "application/json", status)

    def do_POST(self):
        parts = self.path.split("?")[0].strip("/").split("/")
        if len(parts) != 3 or parts[0] not in WHO or parts[1:] != ["cal", "events"]:
            return self.send_error(404)
        if self.headers.get("X-Home") != "1":
            return self.send_json({"error": "Not allowed."}, 403)
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n)) if 0 < n <= 4096 else {}
        except ValueError:
            body = {}
        url = str(body.get("url", "")).replace("webcal://", "https://", 1)
        if not HOSTS.match(url):
            return self.send_json({"error": "Only Proton, Google and Apple calendar links work here."}, 400)
        time.sleep(.3)
        return self.send_json({"events": fake_events(), "days": 7, "at": int(time.time())})

    def do_GET(self):
        parts = self.path.split("?")[0].strip("/").split("/")
        who, rest = parts[0], "/".join(parts[1:]) or "index.html"
        if who not in WHO:
            return self.send_error(404)
        if rest == "me.json":
            if who == "real" and REAL:
                for f in sorted(REAL.glob("*.json")):
                    if json.loads(f.read_text()).get("role") == "owner":
                        return self.send_bytes(f.read_bytes(), "application/json")
                return self.send_error(404)
            d = me_doc(who)
            return self.send_json(d) if d else self.send_error(404)
        if rest == "wx":
            if self.headers.get("X-Home") != "1":
                return self.send_json({"error": "Not allowed."}, 403)
            away = who in ("jason", "demo")
            return self.send_json({"place": "Montreal, CA" if away else "Clifton Park", "home": not away,
                                   "temp": -3 if away else 34, "feels": -9 if away else 27, "word": "Light snow" if away else "Clear",
                                   "icon": "snow" if away else "sun", "wind": 19 if away else 6, "wind_unit": "km/h" if away else "mph",
                                   "hi": -1 if away else 43, "lo": -8 if away else 24, "rain": 60 if away else 3,
                                   "sunrise": "07:12", "sunset": "16:14", "unit": "C" if away else "F", "at": int(time.time()),
                                   "hours": [{"t": f"{h:02d}:00", "temp": (-3 if away else 34) + i, "icon": "snow" if away else "sun",
                                              "rain": 40} for i, h in enumerate(range(10, 16))]})
        if rest == "net.json":
            if who not in ("jason", "demo", "real"):
                return self.send_bytes(b"Not available.", "text/plain", 403)
            t = time.time()
            w = lambda k: abs(math.sin(t / 7 + k)) * 3e6 + 2e4  # noqa: E731
            return self.send_json({"at": int(t), "every": 5, "machines": {
                "nuc": {"down": w(0), "upl": w(1) / 8}, "supernova": {"down": w(2) / 4, "upl": w(3)},
                "pi": {"down": 2e3, "upl": w(4) / 20}}})
        if rest in STATIC or (rest.startswith("fonts/") and rest.endswith(".woff2") and "/.." not in rest):
            f = ROOT / rest
            ctype = {"html": "text/html; charset=utf-8", "css": "text/css", "js": "text/javascript",
                     "woff2": "font/woff2"}[rest.rsplit(".", 1)[1]]
            return self.send_bytes(f.read_bytes(), ctype) if f.exists() else self.send_error(404)
        return self.send_error(404)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print(f"serving on http://127.0.0.1:{PORT}/jason/ /family/ /guest/ /demo/" + (" /real/" if REAL else ""), flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
