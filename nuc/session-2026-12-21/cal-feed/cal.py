"""Appointment calendar feeds (12-21, ticket P1-OPS-print-dammit-calendar-feed-va-voc).

Each person gets one secret subscribe link: https://msdee.example.com/cal/<token>.ics
Her Google Calendar ("From URL") and Jason's Proton Calendar poll it; calendar apps can't sign in, so the link
itself is the key (same idea as the /d/<token> device links). Only the sha256 of a token is stored.

Files (on pat, /data = ~/print-files):
  /data/cal/feeds.json   [{"id", "who": "mom|jason", "hash", "made", "seen", "off"}]
  /data/cal/<who>.ics    built on the PC by cal_build.py from the mail-library notes and copied here
Route (from the NUC address only, before who()):   GET /cal/<token>.ics -> that person's .ics | 404
CLI (on msdee):  python3 cal.py new mom > /tmp/x  -> writes the link ONCE (never print it to a shared screen)
                 python3 cal.py off <id>          -> link stops working at once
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

DIR = Path("/data/cal")
FEEDS = DIR / "feeds.json"
SITE = "https://msdee.example.com"
WHO = ("mom", "jason")
LOCK = threading.Lock()
PATH = re.compile(r"/cal/([A-Za-z0-9_-]{30,80})\.ics")


def _h(tok):
    return hashlib.sha256(tok.encode()).hexdigest()


def _load():
    try:
        return json.loads(FEEDS.read_text())
    except (OSError, ValueError):
        return []


def _save(rows):
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = FEEDS.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, indent=1))
    tmp.replace(FEEDS)


def new(who):
    if who not in WHO:
        raise SystemExit(f"who must be one of {WHO}")
    tok = secrets.token_hex(24)   # 12-22: letters+digits only (Proton rejected a link with _ and -)
    with LOCK:
        rows = _load()
        rows.append({"id": secrets.token_hex(4), "who": who, "hash": _h(tok), "made": int(time.time()), "seen": 0})
        _save(rows)
    return f"{SITE}/cal/{tok}.ics"


def off(fid):
    with LOCK:
        rows = _load()
        for r in rows:
            if r["id"] == fid:
                r["off"] = 1
        _save(rows)


def _send(h, code, body, ctype):
    h.send_response(code)
    h.send_header("Content-Type", ctype)
    h.send_header("Content-Length", str(len(body)))
    h.send_header("Cache-Control", "private, max-age=900")
    h.send_header("X-Robots-Tag", "noindex, nofollow")
    h.send_header("Referrer-Policy", "no-referrer")
    h.end_headers()
    if h.command != "HEAD":   # calendar services may check with HEAD first (12-21: was 501)
        h.wfile.write(body)


def front(h, path, nuc):
    """GET /cal/<token>.ics. True if handled. Unknown, switched-off or malformed links all get the same 404."""
    if h.client_address[0] != nuc or not path.startswith("/cal/"):
        return False
    m = PATH.fullmatch(path)
    row = None
    if m:
        hh = _h(m[1])
        with LOCK:
            rows = _load()
            row = next((r for r in rows if hmac.compare_digest(r["hash"], hh) and not r.get("off")), None)
            if row and time.time() - row.get("seen", 0) > 3600:   # write at most hourly
                row["seen"] = int(time.time())
                _save(rows)
    f = DIR / f"{row['who']}.ics" if row else None
    if not f or not f.exists():
        _send(h, 404, b"Not found\n", "text/plain; charset=utf-8")
        return True
    _send(h, 200, f.read_bytes(), "text/calendar; charset=utf-8")
    return True



# ---- 12-22 appointments section on the home page (Jason: "Mom hers, Jason both" then "She can see mine with a
# filter and so can i"; "Allow me to import single events"; remember "Added"). Data = /data/cal/<who>.json from
# cal_build.py (each event carries uid, a one-event .ics and a pre-filled Google link). Zanetta sees nothing.
#   GET  /api/appts                 -> {"me": "mom|jason", "appts": [...upcoming + last 2 days, both people...]}
#   GET  /api/appts/<who>/<uid>.ics -> that one event as a file (Proton/phone calendar imports it)
#   POST /api/appts/added {who, uid, added} -> remembers per signed-in person (app.py checks CSRF first)
EMAIL = {"user5@example.com": "mom", "user1@example.com": "jason", "user3@example.com": "jason"}
ADDED = DIR / "added.json"
NAMES = {"mom": "Mom", "jason": "Jason"}


def _events(who):
    try:
        return json.loads((DIR / f"{who}.json").read_text())
    except (OSError, ValueError):
        return []


def _added():
    try:
        return json.loads(ADDED.read_text())
    except (OSError, ValueError):
        return {}


def get(h, path, email):
    """True if handled. Only Mom and Jason; anyone else gets 403."""
    if path != "/api/appts" and not path.startswith("/api/appts/"):
        return False
    me = EMAIL.get(email or "")
    if not me:
        h.send(403, {"error": "no"})
        return True
    m = re.fullmatch(r"/api/appts/(mom|jason)/([0-9a-f]{16})\.ics", path)
    if m:
        a = next((a for a in _events(m[1]) if a.get("uid") == m[2]), None)
        if not a:
            h.send(404, {"error": "not found"})
            return True
        b = a["ics"].encode()
        h.send_response(200)
        h.send_header("Content-Type", "text/calendar; charset=utf-8")
        h.send_header("Content-Disposition", f'attachment; filename="{m[1]}-{a["date"]}.ics"')
        h.send_header("Content-Length", str(len(b)))
        h.send_header("Cache-Control", "no-store")
        h.end_headers()
        h.wfile.write(b)
        return True
    if path != "/api/appts":
        h.send(404, {"error": "not found"})
        return True
    since = time.strftime("%Y-%m-%d", time.localtime(time.time() - 2 * 86400))
    done = set(_added().get(me, []))
    out = []
    for who in WHO:
        for a in _events(who):
            if a.get("date", "") >= since and a.get("uid"):
                out.append({"who": who, "name": NAMES[who], "uid": a["uid"], "date": a["date"], "start": a.get("start", ""),
                            "end": a.get("end", ""), "title": a.get("title", ""), "status": a.get("status", ""),
                            "place": a.get("place", ""), "phone": a.get("phone", ""), "with": a.get("with", ""),
                            "details": a.get("details", ""), "google": a.get("google", ""),
                            "added": f"{who}:{a['uid']}" in done})
    out.sort(key=lambda a: (a["date"], a["start"] or "99"))
    h.send(200, {"me": me, "appts": out})
    return True


def post(h, b, email):
    me = EMAIL.get(email or "")
    who, uid = b.get("who"), str(b.get("uid") or "")
    if not me or who not in WHO or not re.fullmatch(r"[0-9a-f]{16}", uid) or not any(a.get("uid") == uid for a in _events(who)):
        h.send(400, {"error": "bad request"})
        return
    with LOCK:
        d = _added()
        s = set(d.get(me, []))
        (s.add if b.get("added", True) else s.discard)(f"{who}:{uid}")
        d[me] = sorted(s)
        DIR.mkdir(parents=True, exist_ok=True)
        tmp = ADDED.with_suffix(".tmp")
        tmp.write_text(json.dumps(d))
        tmp.replace(ADDED)
    h.send(200, {"ok": True})

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "new":
        print(new(sys.argv[2]))
    elif len(sys.argv) == 3 and sys.argv[1] == "off":
        off(sys.argv[2])
    elif len(sys.argv) == 2 and sys.argv[1] == "list":
        for r in _load():
            print(r["id"], r["who"], "off" if r.get("off") else "on", time.strftime("%F %H:%M", time.localtime(r.get("seen") or 0)))
    else:
        raise SystemExit(__doc__)
