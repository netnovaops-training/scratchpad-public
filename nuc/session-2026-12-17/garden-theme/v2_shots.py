"""Signed-in v2 Garden previews: one phone + one desktop shot per region (?g-v2=1&g-layout=full&g-region=R)."""
import os, sys, pathlib
from playwright.sync_api import sync_playwright
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
REG = ["east", "rockies", "alaska", "south", "west", "british"]
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp, dsf in (("phone", {"width": 412, "height": 900}, 2), ("desk", {"width": 1440, "height": 900}, 1)):
        ctx = b.new_context(viewport=vp, device_scale_factor=dsf); pg = ctx.new_page()
        pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
        pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
        pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
        pg.goto("https://example.com/home/"); pg.evaluate("localStorage.setItem('home-theme','garden')")
        for r in REG:
            pg.goto(f"https://example.com/home/?g-v2=1&g-layout=full&g-region={r}", wait_until="networkidle"); pg.wait_for_timeout(3000)
            pg.screenshot(path=str(out / f"{r}-{name}.png"))
            print(r, name, pg.evaluate("(() => { const i = document.querySelector('.gscene img, .gscene'); const a = document.querySelector('.gaddon'); return [i && (i.currentSrc || getComputedStyle(i).backgroundImage).slice(-50), a ? a.getAttribute('src') : 'no-addon']; })()"))
        ctx.close()
    b.close()
