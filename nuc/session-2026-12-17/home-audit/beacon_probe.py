import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
    for u in ("/home/", "/tickets/", "/recipe/"):
        r = pg.goto("https://example.com" + u, wait_until="domcontentloaded")
        print(u, "beacon in html:", "cloudflareinsights" in r.text(), "| cache-control:", r.headers.get("cache-control"), "| cf-ray:", bool(r.headers.get("cf-ray")))
    b.close()
