#!/usr/bin/env python3
"""Add /tickets/code/: one page listing every open ticket that has suggested code (todo-code/<NAME>.md),
grouped computer > project > section, each linking to the existing plain-text /tickets/code/<NAME> view.
Ticket P2-UI-page-suggested-code-grouped-computer-project (default answer: keep it under the ticket app, no Caddy change).
Run on the NUC: python3 patch_todo_code_index.py  (backup to ~/archive/2026-12-10/todo_api.py.bak-codeindex)."""
import shutil
from pathlib import Path

F = Path.home() / "learning-src" / "todo_api.py"
BAK = Path.home() / "archive" / "2026-12-10" / "todo_api.py.bak-codeindex"
src = F.read_text(encoding="utf-8")
if "def suggested_code_index" in src:
    raise SystemExit("already patched")

FUNC = '''

def suggested_code_index():
    """/tickets/code/ (12-10, P2-UI-page-suggested-code-grouped-computer-project): every OPEN ticket with a
    todo-code/<NAME>.md, grouped computer > project > section, each linking to the plain-text code_page view.
    Built from read_list() so the grouping matches the list. Text is HTML-escaped; no script on the page."""
    from html import escape as e
    have = {p.stem for p in CODE_DIR.glob("*.md")}
    body, n = [], 0
    for c in read_list()["computers"]:
        cpart = []
        for p in c["projects"]:
            ppart = []
            for s in p["sections"]:
                items = [i for i in s["items"] if not i["done"] and i["id"] in have]
                if items:
                    n += len(items)
                    ppart.append("<h4>" + e(s["name"]) + "</h4><ul>" + "".join(
                        '<li><a href="' + e(i["id"]) + '">' + e(i["title"]) + "</a> <small>" + e(i["id"])
                        + "</small></li>" for i in items) + "</ul>")
            if ppart:
                cpart.append("<h3>" + e(p["name"]) + "</h3>" + "".join(ppart))
        if cpart:
            body.append("<section><h2>" + e(c["name"]) + "</h2>" + "".join(cpart) + "</section>")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="color-scheme" content="light dark"><title>Suggested code</title><style>'
            ":root{--bg:#f6f5f1;--ink:#1d2327;--muted:#5a666e;--accent:#2a6786;--line:#d9d6cc}"
            "@media (prefers-color-scheme:dark){:root{--bg:#14181b;--ink:#e8e6e1;--muted:#a3adb4;"
            "--accent:#7cc0de;--line:#353e44}}"
            "body{margin:0 auto;max-width:900px;padding:16px;background:var(--bg);color:var(--ink);"
            'font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}'
            "a{color:var(--accent)}small{color:var(--muted)}h2{border-bottom:1px solid var(--line)}"
            "li{margin:6px 0}</style></head><body><p><a href=\\"../\\">Back to tickets</a></p>"
            "<h1>Suggested code</h1><p>" + str(n) + " open tickets have suggested code. "
            "Each link opens the ticket and its code as plain text.</p>" + "".join(body) + "</body></html>")
'''

ANCHOR_FUNC = "\n\ndef one_line(text, limit=1500):"
ROUTE_OLD = '''        elif re.fullmatch(r"/code/P[0-3]-[A-Z]+-[a-z0-9-]+", path):'''
ROUTE_NEW = '''        elif path in ("/code", "/code/"):
            # 12-10 (P2-UI-page-suggested-code-grouped-computer-project): the index of all suggested code
            if path == "/code":
                return self.redirect(308, "/tickets/code/")
            self.send(200, suggested_code_index(), "text/html",
                      csp="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'")
''' + ROUTE_OLD
assert src.count(ANCHOR_FUNC) == 1 and src.count(ROUTE_OLD) == 1
BAK.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(F, BAK)
src = src.replace(ANCHOR_FUNC, FUNC + ANCHOR_FUNC).replace(ROUTE_OLD, ROUTE_NEW)
F.write_text(src, encoding="utf-8")
print("patched; backup", BAK)
