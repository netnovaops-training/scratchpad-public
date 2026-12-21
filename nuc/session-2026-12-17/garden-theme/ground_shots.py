"""12-17 grounding check: items on the ground, several places, phone + desktop; cards hidden to see the scene."""
import os
from playwright.sync_api import sync_playwright
CASES = [("east", "2026-06-15T12:00"), ("rockies", "2026-10-10T09:00"), ("south", "2026-04-10T18:30"), ("japan", "2026-04-05T12:00"),
         ("north", "2026-12-20T12:00"), ("west", "2026-08-01T21:30")]
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    for name, vp, dsf in (("desk", {"width": 1440, "height": 900}, 1), ("phone", {"width": 390, "height": 844}, 2)):
        ctx = b.new_context(viewport=vp, device_scale_factor=dsf); pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)[:140]))
        pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
        pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
        pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
        pg.goto("https://example.com/home/"); pg.evaluate("localStorage.setItem('home-theme','garden')")
        for r, d in CASES[: 6 if name == "desk" else 3]:
            pg.goto(f"https://example.com/home/?g-region={r}&g-date={d}", wait_until="load"); pg.wait_for_timeout(4000)
            pg.evaluate("document.querySelectorAll('main, .top .wrap, .gcritters').forEach(e => e.style.visibility = 'hidden')"); pg.wait_for_timeout(600)
            pg.screenshot(path=f"ground-{name}-{r}.png")
            print(name, r, pg.evaluate("[...document.querySelectorAll('.gground img')].map(i => i.src.split('/garden/')[1].split('?')[0].replace('item/','') + (i.hidden ? '(off)' : '') + '@' + Math.round(parseFloat(i.style.height)))"))
        ctx.close()
    print("errors:", errs); b.close()
