"""Ticket 1204 check (afk run j, 2026-12-09): signed in once, open watch./torrent./sandbox./music.

Prints where each lands and whether the app's own login form shows; saves a phone-width shot per host
(for the ticket, never a sign-in page). Run under pass-cli run with crawl.refs (sign_in needs CRAWL_EMAIL).
"""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in

OUT = "D:/scratchpad/nuc/session-2026-12-09/afk-j/"
APPS = {"tandoor": "https://tandoor.example.com/", "read": "https://example.com/read/",
} or {
    "watch": "https://watch.example.com/dashboard",
    "torrent": "https://torrent.example.com/",
    "sandbox": "https://sandbox.example.com/",
    "music": "https://music.example.com/app/",
}
LOGIN_HINTS = ("input[type=password]",)

with sync_playwright() as pw:
    b = pw.chromium.launch()
    c = b.new_context(viewport={"width": 1280, "height": 800})
    p0 = c.new_page(); sign_in(p0); p0.close()
    for name, u in APPS.items():
        p = c.new_page()
        try:
            r = p.goto(u, wait_until="load", timeout=40000)
            p.wait_for_timeout(5000)
            pw_form = p.locator(LOGIN_HINTS[0]).count()
            body = p.evaluate("document.body.innerText.slice(0,90).replace(/[\\s\\u0080-\\uffff]+/g,' ')")
            print(ascii(f"{name:8} {r.status if r else '-'} -> {p.url[8:60]:52} pwform={pw_form} | {p.title()[:30]} | {body}"))
            p.screenshot(path=f"{OUT}sso-{name}.png")
        except Exception as ex:
            print(ascii(f"{name:8} FAIL {str(ex).splitlines()[0][:90]}"))
        p.close()
    b.close()
