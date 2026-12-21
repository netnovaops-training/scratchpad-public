"""Signed-in screenshots of the /home Garden full-page preview (?g-layout=full), phone + desktop, top and scrolled."""
import os, sys, pathlib
from playwright.sync_api import sync_playwright
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
q = sys.argv[2] if len(sys.argv) > 2 else "g-layout=full"
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp, dsf in (("phone", {"width": 412, "height": 900}, 2), ("desk", {"width": 1440, "height": 900}, 1)):
        ctx = b.new_context(viewport=vp, device_scale_factor=dsf); pg = ctx.new_page()
        pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
        pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
        pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
        pg.goto("https://example.com/home/"); pg.evaluate("localStorage.setItem('home-theme','garden')")
        pg.goto("https://example.com/home/?" + q, wait_until="networkidle"); pg.wait_for_timeout(3500)
        pg.screenshot(path=str(out / f"{name}-top.png"))
        pg.mouse.wheel(0, vp["height"] * 1.2); pg.wait_for_timeout(1200)
        pg.screenshot(path=str(out / f"{name}-scrolled.png"))
        print(name, "gfull:", pg.evaluate("document.documentElement.classList.contains('gfull')"),
              "| scene fixed:", pg.evaluate("(() => { const s = document.querySelector('.gscene'); return s ? getComputedStyle(s).position : 'none'; })()"))
        ctx.close()
    b.close()
