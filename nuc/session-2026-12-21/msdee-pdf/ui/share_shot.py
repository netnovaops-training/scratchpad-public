"""Signed-in phone view as Jason: home (red/black), then a paper's share page (12-21 AFK)."""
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
    pg.goto("https://msdee.example.com/", wait_until="load"); pg.wait_for_timeout(3000)
    pg.reload(wait_until="load"); pg.wait_for_timeout(2500)          # second load: theme from localStorage
    print("who:", pg.evaluate("document.documentElement.dataset.who"), "printer hidden:", pg.evaluate("document.querySelector('#printer').hidden"))
    pg.screenshot(path=O + "jason-home.png")
    pg.fill("#findq", "va"); pg.keyboard.press("Enter"); pg.wait_for_selector(".hit", timeout=20000)
    pg.locator(".hit").first.click(); pg.wait_for_selector("#viewer[open] .share", timeout=20000)
    pg.locator("#viewer .share").click(); pg.wait_for_selector("#sharesheet[open]", timeout=10000)
    pg.screenshot(path=O + "jason-sharesheet.png")
    print("errors:", errs)
    b.close()
