"""Ticket 1215 (stale sweep), afk run j 2026-12-09: signed-in status of paths that old tickets say are broken.

Prints status, final URL and the first words of the page, so a ticket is closed only when the page really works.
Run under pass-cli run with crawl.refs (sign_in needs CRAWL_EMAIL).
"""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in

PATHS = sys.argv[1:] or ["/stock", "/ability", "/study", "/stock/", "/ability/", "/study/"]
with sync_playwright() as pw:
    b = pw.chromium.launch()
    c = b.new_context(viewport={"width": 1280, "height": 800})
    p0 = c.new_page(); sign_in(p0); p0.close()
    for path in PATHS:
        u = path if path.startswith("http") else "https://example.com" + path
        p = c.new_page()
        try:
            r = p.goto(u, wait_until="load", timeout=30000)
            p.wait_for_timeout(1500)
            body = p.evaluate("document.body.innerText.slice(0,80).replace(/[\\s\\u0080-\\uffff]+/g,' ')")
            print(ascii(f"{path:28} {r.status if r else '-'} -> {p.url[8:58]:50} | {p.title()[:30]} | {body}"))
        except Exception as ex:
            print(ascii(f"{path:28} FAIL {str(ex).splitlines()[0][:80]}"))
        p.close()
    b.close()
