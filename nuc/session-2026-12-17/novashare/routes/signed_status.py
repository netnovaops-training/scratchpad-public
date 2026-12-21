"""Signed-in status + title of pages the NUC proxies to the PC (zapto -> pc.home.arpa check, 12-17)."""
import os
from playwright.sync_api import sync_playwright
P = ["/recipe/", "/pi/", "/files/", "/kitchen/", "/casey/", "/home/", "/tickets/", "/garden/"]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
    for u in P:
        r = pg.goto("https://example.com" + u, wait_until="domcontentloaded")
        print(u, r.status if r else None, pg.url.replace("https://example.com", ""), "|", pg.title()[:50])
    b.close()
