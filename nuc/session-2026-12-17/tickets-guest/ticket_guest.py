"""Read-only /tickets for people Jason gives the "tickets" grant (2026-12-17).

Jason: "when I give access to tickets give all the files and access needed", then picked "read-only, no
private ones" and "VA and secrets private". Before this, todo_api.allowed() let only the owner in, so a
tickets grant opened the Caddy gate and then hit a 403.

What a granted person gets: GET "/" (a list of open tickets) and GET "/v/<ticket-name>" (one ticket's
title, status, plan and questions). Nothing else: no writes (POST stays owner-only in todo_api), no
/reports, /done, /code, /api/*, no History lines (they hold paths, hosts and notes). A ticket is private,
and never listed or shown, when its file text mentions the VA claim or secrets (PRIVATE below). Missing
or unreadable people.json = nobody but the owner (fail closed).
"""
import html
import json
import re
from pathlib import Path

PEOPLE = Path.home() / "nuc-homelab" / "auth-data" / "people.json"
CSP = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
# Over-hiding is the safe direction: one stray word hides a ticket, it never shows one.
PRIVATE_CASE = re.compile(r"\bVA\b|\bDAV\b|C&P|\bSSN\b")
PRIVATE_ANY = re.compile(r"va[- ]claim|veteran|secret|password|passkey|pass-cli|proton pass|credential|"
                         r"token|api key|\.env\b|diagnos|medic|homeless|social secur|eviction|user|[\w.+-]+@[\w-]+\.[a-z]{2,}", re.I)
SHOWN = ("Title", "Status", "Priority / Category", "Area", "Issue", "Acceptance Criteria", "Plan")


def level(email):
    """'full' / 'view' for an explicit tickets grant, else None. tickets is EXPLICIT_ONLY, so
    apps_unrestricted does not count (same rule as the auth service)."""
    email = (email or "").strip().lower()
    if not email:
        return None
    try:
        people = json.loads(PEOPLE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    for p in people if isinstance(people, list) else []:
        if (p.get("email") or "").strip().lower() == email:
            for a in p.get("apps") or []:
                if a == "tickets":
                    return "full"
                if a.startswith("tickets:"):
                    return a.split(":", 1)[1] or None
    return None


def private(t):
    text = t.get("text") or ""
    return bool(PRIVATE_CASE.search(text) or PRIVATE_ANY.search(text))


def _page(title, body):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title><style>
body{{margin:0;background:#12091a;color:#f3eaf7;font:1rem/1.55 system-ui,sans-serif}}
main{{width:min(60rem,100% - 2rem);margin:1.5rem auto}} a{{color:#c9a8ff}}
h1{{font-size:1.5rem;margin:.2rem 0 1rem}} .muted{{color:#b8a6c4;font-size:.92rem}}
ul{{list-style:none;padding:0;margin:0}} li{{border-top:1px solid #33213a;padding:.7rem 0}}
li a{{font-weight:600;text-decoration:none}} .pill{{display:inline-block;padding:.05rem .5rem;border-radius:99px;
background:#2a1a33;font-size:.82rem;margin-right:.4rem}} dl{{margin:0}} dt{{color:#b8a6c4;font-size:.9rem;margin-top:1rem}}
dd{{margin:.2rem 0 0;white-space:pre-wrap}}</style></head><body><main>{body}</main></body></html>"""


def _list(tl):
    rows = [t for t in tl.all_tickets() if not private(t)]
    rows.sort(key=lambda t: t["name"])
    items = "".join(
        f'<li><a href="/tickets/v/{html.escape(t["name"])}">{html.escape(t["fields"].get("Title") or t["name"])}</a>'
        f'<br><span class="pill">{html.escape(t["fields"].get("Status") or "")}</span>'
        f'<span class="muted">{html.escape(t["name"])}</span></li>' for t in rows)
    body = (f"<h1>Tickets</h1><p class=muted>{len(rows)} open tickets. Read-only.</p><ul>{items}</ul>")
    return 200, _page("Tickets", body), "text/html"


def _one(tl, name):
    try:
        t = tl.read(name)
    except Exception:  # noqa: BLE001 -- bad name or no such ticket: same answer as a private one
        t = None
    if not t or t["closed"] or private(t):
        return 404, _page("Not found", "<h1>Not found</h1><p><a href=\"/tickets/\">All tickets</a></p>"), "text/html"
    f = t["fields"]
    dl = "".join(f"<dt>{k}</dt><dd>{html.escape(f[k])}</dd>" for k in SHOWN if f.get(k))
    qs = "".join(f"<dt>Question</dt><dd>{html.escape(q['q'])}" + (f"<br>Answer: {html.escape(q['a'])}" if q["a"] else "")
                 + "</dd>" for q in t["questions"])
    body = (f'<p><a href="/tickets/">All tickets</a></p><h1>{html.escape(f.get("Title") or name)}</h1>'
            f'<p class=muted>{html.escape(name)}</p><dl>{dl}{qs}</dl>')
    return 200, _page(f.get("Title") or name, body), "text/html"


def handle_get(tl, path):
    """-> (code, body, content type) for a granted, non-owner reader."""
    if path in ("/", "/index.html", "/list", "/list/"):
        return _list(tl)
    m = re.fullmatch(r"/v/(P[0-3]-[A-Z]+-[a-z0-9-]+)/?", path)
    if m:
        return _one(tl, m.group(1))
    return 404, _page("Not found", "<h1>Not found</h1><p><a href=\"/tickets/\">All tickets</a></p>"), "text/html"
