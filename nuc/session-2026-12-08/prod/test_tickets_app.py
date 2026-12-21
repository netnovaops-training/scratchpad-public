"""Ticket app route check (P2-UI-one-ticket-app-beta 7/8, 2026-12-08; production paths since the switch). Runs on the NUC against the LIVE ticket
server on loopback (127.0.0.1:8788), with the owner header read from todo_api.ADMIN (never printed).
    python3 ~/nuc-homelab/tickets-app/test_tickets_app.py [TICKET_NO]    -> "ALL PASS" or the failing checks
It writes NOTHING: every POST here is one the server must refuse (no owner, cross-site, wrong type, too long, empty,
bad number), so a pass proves the guards, and a fail can only mean a guard is missing (the check says which).
Default ticket 1169 (closed, has a trophy and an Ask)."""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path.home() / "learning-src"))
import todo_api  # noqa: E402

BASE = "http://127.0.0.1:8788"   # Caddy handle_path strips /tickets before todo_api sees the path
TID = sys.argv[1] if len(sys.argv) > 1 else "1169"
OWNER = {"X-Auth-Email": todo_api.ADMIN}
fails = []


def req(path, method="GET", body=None, headers=None, raw=None):
    """-> (status, headers, bytes). Never raises on HTTP errors."""
    h = dict(headers or {})
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if data is not None and "Content-Type" not in h:
        h["Content-Type"] = "application/json"
    r = urllib.request.Request(BASE + path, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=30) as x:
            return x.status, x.headers, x.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()
    except urllib.error.URLError as e:   # server hung up before reading a too-big body: refused (413-like)
        if "Broken pipe" in str(e) or "reset" in str(e).lower():
            return 413, {}, b""
        raise


def check(ok, what):
    if not ok:
        fails.append(what)


# 1. Pages and static files (owner)
for path, ctype in (("/", "text/html"), ("/app.js", "javascript"), ("/app.css", "text/css"),
                    ("/ticket.js", "javascript")):
    st, hd, b = req(path, headers=OWNER)
    check(st == 200 and ctype in (hd.get("Content-Type") or ""), f"{path} -> {st} {hd.get('Content-Type')}")
st, hd, b = req("/", headers=OWNER)
csp = hd.get("Content-Security-Policy") or ""
check("script-src 'self'" in csp and "frame-ancestors 'none'" in csp, "app page has the CSP")
check((hd.get("X-Content-Type-Options") or "").lower() == "nosniff", "app page sends nosniff")
check("<title>Tickets</title>" in b.decode("utf-8", "replace"), "the app is called Tickets (no beta)")
for bad in ("/../todo_api.py", "/todo_api.py", "/img/../../x.jpg", "/.env", "/old/../todo_api.py",
            "/api/shot/1/../../x.jpg"):
    st, _, _ = req(bad, headers=OWNER)
    check(st in (403, 404), f"{bad} must be refused, got {st}")

# 2. Data API (owner)
st, _, b = req("/api/progress", headers=dict(OWNER, Accept="application/json"))
check(st == 200 and isinstance(json.loads(b or b"null"), (dict, list)), f"list data /api/progress -> {st}")
st, _, b = req(f"/api/ticket/{TID}", headers=OWNER)
t = json.loads(b) if st == 200 else {}
check(st == 200, f"ticket {TID} JSON -> {st}")
for k in ("asks",):
    check(k in t, f"ticket JSON has '{k}'")
st, _, b = req(f"/api/ticket/{TID}/asks", headers=OWNER)
check(st == 200 and isinstance(json.loads(b), list), f"asks -> {st}")
st, _, _ = req("/api/ticket/999999", headers=OWNER)
check(st == 404, f"unknown ticket -> {st}")
st, _, _ = req("/api/ticket/12a", headers=OWNER)
check(st in (400, 404), f"bad ticket number -> {st}")   # app mode: the old by-name lookup answers 400

# 3. Nothing without the owner header
for path in ("/", f"/api/ticket/{TID}", f"/api/ticket/{TID}/asks", f"/api/ticket/{TID}/pdf",
             "/api/progress"):
    st, _, _ = req(path)
    check(st in (401, 403), f"no owner: GET {path} -> {st}")

# 4. Writes: every one of these must be refused (so nothing is written)
SAME = dict(OWNER, **{"Sec-Fetch-Site": "same-origin"})
posts = [f"/api/ticket/{TID}/answer", f"/api/ticket/{TID}/note", f"/api/ticket/{TID}/ask",
         f"/api/ticket/{TID}/rejudge", f"/api/ticket/{TID}/restore", "/api/new"]
for p in posts:
    st, _, _ = req(p, "POST", {"text": "x"})
    check(st in (401, 403), f"no owner: POST {p} -> {st}")
    st, _, _ = req(p, "POST", {"text": "x"}, dict(OWNER, **{"Sec-Fetch-Site": "cross-site"}))
    check(st == 403, f"cross-site: POST {p} -> {st}")
    st, _, _ = req(p, "POST", headers=dict(SAME, **{"Content-Type": "text/plain"}), raw=b'{"text":"x"}')
    check(400 <= st < 500, f"text/plain body: POST {p} -> {st}")
    st, _, _ = req(p, "POST", headers=SAME, raw=b"{not json")
    check(st == 400, f"broken JSON: POST {p} -> {st}")
st, _, _ = req(f"/api/ticket/{TID}/ask", "POST", {"text": "x" * 1001}, SAME)
check(st == 400, f"ask 1001 chars -> {st}")
st, _, _ = req(f"/api/ticket/{TID}/ask", "POST", {"text": "   "}, SAME)
check(st == 400, f"ask blank -> {st}")
st, _, _ = req(f"/api/ticket/{TID}/note", "POST", {"text": "x" * 5000}, SAME)
check(st in (400, 413), f"note 5000 chars -> {st}")
st, _, _ = req("/api/new", "POST", {"title": "ab"}, SAME)
check(st == 400, f"new ticket, 2-char title -> {st}")
st, _, _ = req("/api/ticket/999999/ask", "POST", {"text": "x"}, SAME)
check(st == 404, f"ask on unknown ticket -> {st}")
st, _, _ = req(f"/api/ticket/{TID}/ask", "POST", headers=SAME, raw=b"x" * 2_000_000)
check(st in (400, 413), f"2 MB body -> {st}")

for n in (0, 7, "1", True):   # 12-08 re-judge / restore: badge number must be 1-6 (refused = nothing written)
    for k in ("rejudge", "restore"):
        st, _, _ = req(f"/api/ticket/{TID}/{k}", "POST", {"n": n}, SAME)
        check(st == 400, f"{k} n={n!r} -> {st}")
print("ALL PASS" if not fails else "FAIL:\n  " + "\n  ".join(fails))
sys.exit(1 if fails else 0)
