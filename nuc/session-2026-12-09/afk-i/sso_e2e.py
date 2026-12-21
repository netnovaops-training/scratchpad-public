"""Signed in to the household SSO once, then open each app host; record where it lands (signed in or bounced)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
APPS = ["https://drop.example.com/", "https://studio.example.com/", "https://msdee.example.com/"]
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(viewport={"width": 1280, "height": 800}); p0 = c.new_page(); sign_in(p0); p0.close()
    for u in APPS:
        p = c.new_page()
        try:
            r = p.goto(u, wait_until="load", timeout=30000); p.wait_for_timeout(2500)
            t = p.title()[:40]; body = p.evaluate("document.body.innerText.slice(0,90).replace(/[\s\u0080-\uffff]+/g,' ')")
            print(ascii(f"{u[8:45]:38} {r.status if r else '-'} -> {p.url[8:60]:52} | {t} | {body}"))
        except Exception as ex: print(ascii(f"{u[8:45]:38} FAIL {str(ex).splitlines()[0][:70]}")
        p.close()
    b.close()
