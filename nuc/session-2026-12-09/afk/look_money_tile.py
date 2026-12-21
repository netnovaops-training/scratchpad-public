"""12-09 afk: /home Money tile opens Actual Budget on the tailnet (was the /money 404)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
sys.stdout.reconfigure(encoding="utf-8")
import ticket_shot as ts
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 412, "height": 900}); pg = ctx.new_page()
    ts.sign_in(pg)
    pg.goto("https://example.com/home/", wait_until="load", timeout=45000); pg.wait_for_timeout(4000)
    a = pg.locator("a[href*='tail42aedd']")
    print("money links:", a.count(), "| /money links:", pg.locator("a[href='/money']").count())
    if a.count():
        print("visible:", a.first.is_visible())
        print("tile text:", a.first.text_content()[:60].replace(chr(10), " / "), "| target:", a.first.get_attribute("target"))
        pg2 = ctx.new_page(); r = pg2.goto(a.first.get_attribute("href"), wait_until="load", timeout=30000)
        print("opened:", pg2.url.split("?")[0], r.status, "|", pg2.title())
    b.close()
