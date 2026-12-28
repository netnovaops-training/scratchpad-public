"""shots.py (2026-12-21): before/after phone pictures for the report (signed in, dark, 412 px, DPR 1)."""
import os, sys
from playwright.sync_api import sync_playwright
out = sys.argv[1]
PAGES = [("before-novashare.png", "https://drop.example.com/old"), ("before-abyss-shares.png", "https://abyss.example.com/shares"),
         ("after-novashare.png", "https://drop.example.com/"), ("after-abyss-send.png", "https://abyss.example.com/new"),
         ("after-abyss-sent.png", "https://abyss.example.com/sent")]
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 412, "height": 823}, color_scheme="dark"); pg = ctx.new_page()
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.locator("input[type=password]").press("Enter"); pg.wait_for_timeout(4000)
    for name, url in PAGES:
        pg.goto(url); pg.wait_for_timeout(2500); pg.screenshot(path=os.path.join(out, name)); print(name)
    b.close()
