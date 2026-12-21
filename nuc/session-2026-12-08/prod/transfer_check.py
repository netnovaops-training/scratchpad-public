"""transfer_check.py MODE [PORT] - route check for the ticket app switch (TRANSFER.md, 2026-12-08). Runs on the NUC
against loopback with the owner header (todo_api.ADMIN, never printed). Reads only: no POST is sent.
    python3 ~/nuc-homelab/tickets-app/transfer_check.py app [8788]   LIVE = "app": /tickets/ is the app
    python3 ~/nuc-homelab/tickets-app/transfer_check.py old [8788]   LIVE = "old": as before the switch
-> "ALL PASS" or the failing routes. Ticket used: 1169 (closed, trophy, an Ask)."""
import http.client
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "learning-src"))
import todo_api  # noqa: E402

MODE = sys.argv[1] if len(sys.argv) > 1 else "app"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8788
H = {"X-Auth-Email": todo_api.ADMIN, "Accept": "application/json"}
fails = []


def get(path, headers=H):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=60)
    c.request("GET", path, headers=headers)
    r = c.getresponse()
    return r.status, r.getheader("Location") or "", r.getheader("Content-Type") or "", r.read()


def want(path, status, ctype="", loc="", has=b"", js=None):
    st, lo, ct, b = get(path)
    ok = st == status and ctype in ct and (not loc or lo == loc) and has in b
    if ok and js:
        try:
            ok = js(json.loads(b))
        except ValueError:
            ok = False
    if not ok:
        fails.append(f"{path}: got {st} {ct} {lo!r}, want {status} {ctype} {loc!r}")


if MODE == "app":
    want("/", 200, "text/html", has=b"<title>Tickets</title>")
    want("/index.html", 200, "text/html", has=b"app.js")
    for f, ct in (("/app.js", "javascript"), ("/app.css", "text/css"), ("/ticket.js", "javascript")):
        want(f, 200, ct)
    want("/api/progress", 200, "json", js=lambda j: len(j.get("rows", [])) > 100)
    want("/api/ticket/1169", 200, "json", js=lambda j: "results" in j and "asks" in j and j.get("case"))
    want("/api/ticket/1169/asks", 200, "json", js=lambda j: isinstance(j, list))
    want("/api/ticket/999999", 404)
    want("/t/1169", 302, loc="/tickets/#t/1169")
    want("/t/1169/", 302, loc="/tickets/#t/1169")
    for p in ("/beta", "/beta/", "/progress", "/list"):
        want(p, 308, loc="/tickets/")
    want("/beta/app.js", 200, "javascript")             # old bookmarks to files still answer
    want("/beta/api/progress", 200, "json")
    want("/old", 308, loc="/tickets/old/")
    want("/old/", 200, "text/html")                     # the old list
    want("/old/t/1169", 200, "text/html")               # the old case page
    want("/stats", 200, "text/html")
    want("/done", 200, "text/html")
    want("/api/ticket/P1-NET-drop-intake-refused-every-page-allowed", 200)   # old pages' own API (by name) untouched
    for bad in ("/../todo_api.py", "/old/../todo_api.py", "/img/../../x.jpg", "/todo_api.py", "/.env"):
        st, *_ = get(bad)
        if st not in (403, 404):
            fails.append(f"{bad}: must be refused, got {st}")
else:
    want("/", 200, "text/html")
    want("/beta/", 200, "text/html", has=b"<title>Tickets</title>")
    want("/beta/api/progress", 200, "json")
    want("/t/1169", 200, "text/html")
    want("/beta/api/ticket/1169", 200, "json")
st, *_ = get("/", headers={})
if st != 403:
    fails.append(f"no owner header: / -> {st}, want 403")
print("ALL PASS" if not fails else "FAIL:\n  " + "\n  ".join(fails))
sys.exit(1 if fails else 0)
