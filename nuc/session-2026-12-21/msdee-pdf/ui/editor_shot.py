"""Signed-in phone view as Jason: open a paper, press Fix the words, screenshot the editor (12-21 AFK). Saves nothing."""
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
    pg.goto("https://msdee.example.com/", wait_until="load"); pg.wait_for_timeout(2500)
    pg.fill("#findq", "hearing aids"); pg.keyboard.press("Enter"); pg.wait_for_selector(".hit", timeout=20000)
    pg.locator(".hit").first.click(); pg.wait_for_selector("#viewer[open] .fixw", timeout=20000)
    pg.screenshot(path=O + "jason-viewer-fixw.png")
    pg.locator("#viewer .fixw").click(); pg.wait_for_selector("#editor[open] textarea", timeout=20000)
    pg.wait_for_timeout(600)
    print("blocks:", pg.locator("#editor textarea").count(), "page width:", pg.evaluate("document.documentElement.scrollWidth"))
    pg.screenshot(path=O + "jason-editor.png")
    print("errors:", errs)
    b.close()
