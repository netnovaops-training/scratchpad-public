#!/usr/bin/env python3
"""reports_page.py - /tickets/reports/: Jason's work reports, readable on the phone (2026-12-09).

Jason: "What about on the Nas or something" + "No screenshots" - after a report could not be attached in chat.
Served by todo_api.py (port 8788, behind the /tickets sign-in; todo_api's allowed() also refuses anyone but the owner).
Files: ~/nuc-homelab/reports/<name>.html (NOT web/public, which anyone can read). Written by
D:/scratchpad/tools/publish_report.py, which strips pictures and scripts first.
    GET /reports, /reports/       newest-first list (title + date)
    GET /reports/<name>.html      one report; name = lowercase letters, digits, dashes only
    GET /reports/<name>.pdf       its PDF, made by the Pi studio MCP (Jason 12-09: "my cloud container ... add them in")
Every report is sent with a CSP that allows no script and no images: a report is text and tables only.
OUTCOME 2026-12-09: see test_reports_page.py (names, traversal, CSP, list order).
"""
import datetime as dt
import html
import re
from pathlib import Path

DIR = Path.home() / "nuc-homelab" / "reports"
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,80}\.(?:html|pdf)")
CSP = ("default-src 'none'; style-src 'unsafe-inline'; img-src 'none'; script-src 'none'; base-uri 'none'; "
       "form-action 'none'; frame-ancestors 'none'")
# PDFs: no default-src/object-src limit, which can stop Chrome's built-in PDF viewer; still never framed elsewhere
PDF_CSP = "frame-ancestors 'none'"
TITLE = re.compile(r"<title>(.*?)</title>", re.S | re.I)


def _list() -> str:
    rows = []
    for p in sorted(DIR.glob("*.html"), key=lambda p: p.stat().st_mtime, reverse=True) if DIR.is_dir() else []:
        if not NAME.fullmatch(p.name):
            continue
        pdf = p.with_suffix(".pdf")
        pdf_link = f' <a href="/tickets/reports/{pdf.name}">PDF</a>' if pdf.is_file() else ""
        t = TITLE.search(p.read_text(encoding="utf-8", errors="replace")[:4000])
        when = dt.datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        rows.append(f'<li><a href="/tickets/reports/{p.name}">{html.escape(t.group(1).strip() if t else p.stem)}</a>'
                    f'{pdf_link} <span>{when}</span></li>')
    body = "\n".join(rows) or "<li>No reports yet.</li>"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Reports</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:760px;margin:24px auto;padding:0 16px;color:#1d2327;background:#f6f5f1}}
@media (prefers-color-scheme:dark){{body{{color:#e8e6e1;background:#14181b}}a{{color:#7cc0de}}}}
ul{{list-style:none;padding:0}}li{{padding:10px 0;border-bottom:1px solid #8884}}li span{{display:block;opacity:.7;font-size:.85rem}}
a{{color:#2a6786}}</style></head><body><h1>Reports</h1><p><a href="/tickets/">Back to tickets</a></p>
<ul>
{body}
</ul></body></html>"""


def handle_get(path: str):
    """For todo_api.py's do_GET: (code, body, content type) for /reports..., else None."""
    if path in ("/reports", "/reports/"):
        return 200, _list(), "text/html"
    if not path.startswith("/reports/"):
        return None
    name = path[len("/reports/"):]
    p = DIR / name
    if not NAME.fullmatch(name) or not p.is_file() or p.resolve().parent != DIR.resolve():
        return 404, '{"error":"not found"}', "application/json"
    return 200, p.read_bytes(), ("application/pdf" if name.endswith(".pdf") else "text/html")
