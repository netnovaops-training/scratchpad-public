"""12-17: aurora + stars + tint check: forced aurora on clear winter nights, desk and phone."""
import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    for name, vp in (("desk", {"width": 1440, "height": 900}), ("phone", {"width": 390, "height": 844})):
        ctx = b.new_context(viewport=vp); pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)[:140]))
        pg.goto("https://example.com/auth/?next=/home/", timeout=90000); pg.click("details.pw-fallback summary")
        pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
        pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
        pg.goto("https://example.com/home/"); pg.evaluate("localStorage.setItem('home-theme','garden')")
        for sc in ("alaska-winter-night", "north-winter-night", "rockies-summer-night", "east-summer-evening"):
            pg.goto(f"https://example.com/home/?g-scene={sc}&g-date=2026-12-10T22:30&g-wx=clear&g-aurora=1", wait_until="domcontentloaded", timeout=60000)
            pg.wait_for_timeout(6000)
            pg.evaluate("document.querySelectorAll('main, .top .wrap, .gcritters').forEach(e => e.style.visibility = 'hidden')"); pg.wait_for_timeout(500)
            pg.screenshot(path=f"aurora-{name}-{sc}.png")
            print(name, sc, pg.evaluate("({fx: !!document.querySelector('.gskyfx'), au: !!document.querySelector('.gaurora'), stars: document.querySelectorAll('.gstars i').length, tint: (document.querySelector('.gtint')||{}).style?.backgroundColor})"))
        ctx.close()
    print("errors:", errs); b.close()
