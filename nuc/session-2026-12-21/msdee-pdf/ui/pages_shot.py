"""Signed in as Jason: / (Mom, purple), /jason (red+black), /casey (pink) with the Ask-for-a-scan box open (12-21 AFK)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
O = "D:/scratchpad/nuc/session-2026-12-21/msdee-pdf/ui/shots/"
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    assert sign_in(pg)
    for path, name in (("/", "mom"), ("/jason", "jason"), ("/casey", "casey")):
        pg.goto("https://msdee.example.com" + path, wait_until="load"); pg.wait_for_timeout(2500)
        print(path, "who:", pg.evaluate("document.documentElement.dataset.who"), "bg:", pg.evaluate("getComputedStyle(document.body).backgroundColor"))
        pg.screenshot(path=O + f"page-{name}-top.png")
        pg.locator("#askscan summary").click(); pg.wait_for_timeout(300)
        pg.locator("#askscan").scroll_into_view_if_needed(); pg.screenshot(path=O + f"page-{name}-ask.png")
    pg.goto("https://msdee.example.com/find", wait_until="load"); pg.wait_for_timeout(1500)
    print("/find after /casey who:", pg.evaluate("document.documentElement.dataset.who"), "home:", pg.evaluate("homelink.getAttribute('href')"))
    print("errors:", errs)
    b.close()
