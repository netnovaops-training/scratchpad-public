"""Device links for Print Dammit (12-21 AFK, Jason: "no sign-on at all ... a one-time link that logs our devices in
forever, even if we wipe our caches or cookies"). Replaces the household SSO in front of msdee.

Each phone/PC gets its own private link  https://msdee.example.com/d/<token>  (32 random bytes).
- Opening it sets the cookie pd_dev=<token> (400 days, the browser maximum; renewed on every visit) and opens the app.
- Cookies wiped / private browsing: open the same link again. The installed app's start_url IS the link (the manifest
  is made per device), so the app never locks out.
- The server keeps only sha256(token). Jason can switch a link off (lost phone) or make a new one from the Devices card.
- NUC Caddy calls GET /api/device/verify (forward_auth) for every request: 200 + X-Auth-Email = the device's person,
  else a plain "open your link" page. Caddy strips any X-Auth-Email a visitor sends (see Caddyfile.nuc).
Routes (all from the NUC address only, before the app's who()):
  GET  /d/<token>                -> set cookie, 303 to /
  GET  /api/device/verify        -> 200 + X-Auth-Email | 401 page
  GET  /manifest.webmanifest     -> manifest with start_url /d/<token> for this device
Jason only (after who()):  GET /api/devices,  POST /api/devices {action: new|off, name, who: mom|jason, id}
CLI (on msdee, sends nothing):  python3 devices.py new "Mom phone" mom   -> prints the link ONCE (pipe it, never show)
"""
import hashlib
import hmac
import json
import re
import secrets
import sys
import threading
import time
from pathlib import Path

DATA = Path("/data") if Path("/data").exists() else Path(__file__).with_name("data")
FILE = DATA / "devices.json"
SITE = "https://msdee.example.com"
WHO = {"mom": "user5@example.com", "jason": "user1@example.com", "z": "zanetta@msdee.local"}
JASON = {"user1@example.com", "user3@example.com"}
AGE = 400 * 86400
LOCK = threading.Lock()
TOK = re.compile(r"[A-Za-z0-9_-]{40,60}")
PAGE = """<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><title>Print Dammit</title>
<body style="font:20px/1.5 system-ui;background:#faf7fd;color:#2b2233;max-width:30em;margin:3em auto;padding:0 1em">
<h1 style="color:#6f4fb3">Print Dammit</h1><p>{msg}</p></body>"""


def _load():
    try:
        return json.loads(FILE.read_text())
    except (OSError, ValueError):
        return []


def _save(rows):
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, indent=1))
    tmp.replace(FILE)


def _h(tok):
    return hashlib.sha256(tok.encode()).hexdigest()


def lookup(tok, touch=True):
    """The device row for a token, or None (unknown or switched off)."""
    if not tok or not TOK.fullmatch(tok):
        return None
    h = _h(tok)
    with LOCK:
        rows = _load()
        row = next((r for r in rows if hmac.compare_digest(r["hash"], h) and not r.get("off")), None)
        if row and touch and time.time() - row.get("seen", 0) > 3600:   # write at most hourly
            row["seen"] = int(time.time())
            _save(rows)
    return row


def new(name, who):
    tok = secrets.token_urlsafe(32)
    with LOCK:
        rows = _load()
        rows.append({"id": secrets.token_hex(4), "name": name[:40], "who": WHO[who], "hash": _h(tok),
                     "made": int(time.time()), "seen": 0})
        _save(rows)
    return f"{SITE}/d/{tok}"


def cookie_of(h):
    m = re.search(r"(?:^|;\s*)pd_dev=([A-Za-z0-9_-]+)", h.headers.get("Cookie") or "")
    return m[1] if m else ""


def set_cookie(h, tok):
    h.send_header("Set-Cookie", f"pd_dev={tok}; Max-Age={AGE}; Path=/; Secure; HttpOnly; SameSite=Lax")


def page(h, code, msg):
    b = PAGE.format(msg=msg).encode()
    h.send_response(code)
    h.send_header("Content-Type", "text/html; charset=utf-8")
    h.send_header("Content-Length", str(len(b)))
    h.send_header("Cache-Control", "no-store")
    h.end_headers()
    h.wfile.write(b)


def front(h, path, nuc):
    """Routes that run before who(). True if handled."""
    if h.client_address[0] != nuc:
        return False
    m = re.fullmatch(r"/d/([A-Za-z0-9_-]{1,80})", path)
    if m:
        if not lookup(m[1]):
            page(h, 403, "This link doesn't work any more. Get a new one by email: <a href=\"/link\">msdee.example.com/link</a>")
            return True
        h.send_response(303)
        set_cookie(h, m[1])
        home = {"user1@example.com": "/jason", "zanetta@msdee.local": "/casey"}   # Mom = /
        h.send_header("Location", home.get(lookup(m[1], touch=False).get("who", ""), "/"))   # own page = own colours
        h.send_header("Cache-Control", "no-store")
        h.send_header("Referrer-Policy", "no-referrer")
        h.send_header("Content-Length", "0")
        h.end_headers()
        return True
    if path == "/api/device/verify":
        row = lookup(cookie_of(h))
        if not row:
            page(h, 401, "This phone or computer isn't set up yet. Open the Print Dammit link Jason sent you "
                         "(it's saved on your home screen or in your messages), or get a new one by email: <a href=\"/link\">msdee.example.com/link</a>")
            return True
        h.send_response(200)
        h.send_header("X-Auth-Email", row["who"])
        h.send_header("Content-Length", "0")
        h.end_headers()
        return True
    if path == "/manifest.webmanifest":
        tok = cookie_of(h)
        m = json.loads((Path(__file__).with_name("static") / "manifest.webmanifest").read_text())
        if lookup(tok, touch=False):
            m["start_url"] = f"/d/{tok}"   # the installed app opens through its own link: never locked out
        h.send(200, json.dumps(m), "application/manifest+json")
        return True
    return False


def renew(h):
    """Called on the home page: push the cookie's 400 days forward (browsers cap a cookie at 400 days)."""
    tok = cookie_of(h)
    if lookup(tok, touch=False):
        h.xh = [("Set-Cookie", f"pd_dev={tok}; Max-Age={AGE}; Path=/; Secure; HttpOnly; SameSite=Lax")]


def api(h, path, email, body=None):
    if path != "/api/devices":
        return False
    if email not in JASON:
        h.send(403, {"error": "Jason only"})
        return True
    if body is None:
        h.send(200, [{k: r.get(k) for k in ("id", "name", "who", "made", "seen", "off")} for r in _load()])
        return True
    act = body.get("action")
    if act == "new" and body.get("who") in WHO and str(body.get("name") or "").strip():
        h.send(200, {"link": new(re.sub(r"[^\w .'-]", "", str(body["name"]))[:40], body["who"])})
    elif act == "off" and re.fullmatch(r"[0-9a-f]{8}", str(body.get("id") or "")):
        with LOCK:
            rows = _load()
            for r in rows:
                if r["id"] == body["id"]:
                    r["off"] = int(time.time())
            _save(rows)
        h.send(200, {"ok": True})
    else:
        h.send(400, {"error": "bad request"})
    return True


if __name__ == "__main__" and len(sys.argv) == 4 and sys.argv[1] == "new":
    print(new(sys.argv[2], sys.argv[3]))
