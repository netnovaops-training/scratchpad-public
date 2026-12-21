# 12-18: how /home looks in the Deep Space theme (what other people get by default)
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page()
    sign_in(pg); pg.goto("https://example.com/home/"); pg.evaluate("localStorage.setItem('home-theme','deep-space')")
    pg.goto("https://example.com/home/", wait_until="networkidle"); pg.wait_for_timeout(4000)
    for y in (0, 700, 1600):
        pg.evaluate(f"scrollTo(0,{y})"); pg.wait_for_timeout(600); pg.screenshot(path=f"home-flower/space-{y}.png")
    pg.evaluate("localStorage.removeItem('home-theme')"); b.close()
