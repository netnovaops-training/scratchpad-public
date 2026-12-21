import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
    pg.on("requestfailed", lambda r: print("FAILED", r.url[:140], r.failure))
    pg.goto("https://example.com/home/", wait_until="networkidle"); pg.wait_for_timeout(4000)
    print(pg.evaluate("[...document.querySelectorAll('.app .glyph img, img')].filter(i=>i.src && !i.src.includes('example.com')).map(i=>i.src).slice(0,5)"))
    print(pg.evaluate("getComputedStyle(document.querySelector('input[type=radio]')?.closest('label')||document.body).height"))
    b.close()
