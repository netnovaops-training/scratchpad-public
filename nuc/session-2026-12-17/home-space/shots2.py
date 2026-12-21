"""/home spacing check: signed-in full-page shots, phone 390 + desk 1440, Garden + Deep Space. argv: outdir."""
import os, sys, pathlib
from playwright.sync_api import sync_playwright
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp in (("phone", {"width": 390, "height": 844}), ("desk", {"width": 1440, "height": 900})):
        ctx = b.new_context(viewport=vp, device_scale_factor=1); pg = ctx.new_page()
        pg.goto("https://example.com/auth/?next=/home/", timeout=90000); pg.click("details.pw-fallback summary")
        pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
        pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
        for th in ("garden", "deep-space"):
            pg.goto("https://example.com/home/", wait_until="domcontentloaded", timeout=60000)
            pg.evaluate(f"localStorage.setItem('home-theme','{th}')")
            pg.goto("https://example.com/home/?g-date=2026-12-10", wait_until="domcontentloaded", timeout=60000)
            pg.wait_for_timeout(5000)
            pg.screenshot(path=str(out / f"{name}-{th}.png"), full_page=True); pg.click("#prefs > summary"); pg.wait_for_timeout(600); pg.screenshot(path=str(out / f"{name}-{th}-open.png"))
            print(name, th, "scrollW>W:", pg.evaluate("document.documentElement.scrollWidth > innerWidth"))
        ctx.close()
    b.close()
