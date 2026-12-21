#!/usr/bin/env python3
"""beta_preview.py - serve the ticket app preview at /tickets/beta/ (P2-UI-one-ticket-app-beta, part 2/8, 2026-12-07).

Jason 2026-12-07 opened https://example.com/tickets/beta/ on his phone and got {"error":"not found"}: the preview
only existed as files on the PC. todo_api.py (behind the household sign-in AND its own Jason-only check) now hands
GET /beta/... here. Files come from ~/nuc-homelab/tickets-app/preview, and only these: index.html, app.js, app.css,
data.js and img/<digits>.jpg (a fixed list, so no other file in that folder or above it can be read). The preview
holds real ticket rows, which is why it is not under web/public (that folder is served to anyone, checked 12-07).
Writes in the preview are fake (it says so). Part 3/8 replaces this with the real beta app.
CSP: the preview uses inline style attributes and Google Fonts, so styles allow 'unsafe-inline' and the two Google
font hosts; scripts are 'self' only (no inline script in the preview).
"""
import pathlib
import re

ROOT = pathlib.Path.home() / "nuc-homelab" / "tickets-app" / "preview"
FILES = {"index.html": "text/html", "app.js": "text/javascript", "app.css": "text/css", "data.js": "text/javascript",
         "ticket.js": "text/javascript"}   # round 3 (12-07): ticket page split out (skyline.png dropped same day)
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; base-uri 'none'; "
       "form-action 'none'; frame-ancestors 'none'")
_IMG = re.compile(r"img/(\d{1,4}|g-(?:down|up|work|finish|sky)-\d{1,2})\.jpg")   # + GPU set per colour (12-07 round 1)


def handle_get(path):
    """GET path as todo_api sees it (prefix /tickets already stripped). -> (code, body, ctype) or None (not ours)."""
    if path in ("/beta", "/beta/"):
        name = "index.html"
    elif path.startswith("/beta/"):
        name = path[len("/beta/"):]
    else:
        return None
    if name in FILES:
        p, ctype = ROOT / name, FILES[name]
    elif _IMG.fullmatch(name):
        p, ctype = ROOT / name, "image/jpeg"
    else:
        return (404, '{"error":"not found"}', "application/json")
    try:
        return (200, p.read_bytes(), ctype)
    except OSError:
        return (404, '{"error":"not found"}', "application/json")
