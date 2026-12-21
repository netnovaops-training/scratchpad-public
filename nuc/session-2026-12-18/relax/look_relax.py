"""12-18 relax.example.com signed-out check: console errors / CSP, Start, Outside frame drawing, no Still chip."""
import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1600, "height": 900})
    errs = []; pg.on("console", lambda m: errs.append(m.text[:160]) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("https://relax.example.com/?t=1"); pg.wait_for_timeout(3000)
    pg.click("#start"); pg.wait_for_timeout(9000)
    print("title", pg.title(), "| wallMode hidden", pg.evaluate("document.getElementById('wallMode').hidden"),
          "| frame", pg.evaluate("document.getElementById('outside').getAttribute('src')"),
          "| canvases", pg.frame_locator("#outside").locator("canvas").count(),
          "| radio", pg.evaluate("document.getElementById('station').textContent"))
    pg.screenshot(path="relax-1.png"); pg.click("#menuBtn"); pg.wait_for_timeout(800); pg.screenshot(path="relax-menu.png")
    print("errors", errs[:8]); b.close()
