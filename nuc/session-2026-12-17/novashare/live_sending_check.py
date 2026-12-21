"""Signed-in check of the LIVE Novashare /sending page: do its CSS and JS load and pass integrity? (12-17 white page)"""
import os, sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 412, "height": 900})
    bad = []
    pg.on("console", lambda m: bad.append(m.text[:160]) if m.type == "error" else None)
    pg.on("requestfailed", lambda r: bad.append("FAILED " + r.url.split("?")[0]))
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
    r = pg.goto("https://drop.example.com/sending", wait_until="networkidle"); pg.wait_for_timeout(2500)
    print("status", r.status if r else None, "| url", pg.url.split("?")[0])
    print("background:", pg.evaluate("getComputedStyle(document.body).backgroundColor"), "| state:", pg.locator("#state").inner_text() if pg.locator("#state").count() else "-")
    for x in bad: print("  ", x)
    pg.screenshot(path=sys.argv[1]); b.close()
