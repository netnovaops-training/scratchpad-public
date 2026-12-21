"""12-17 check: full page default, v2 live, Garden place chooser, Motion override under reduced motion."""
import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, reduced_motion="reduce"); pg = ctx.new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
    pg.goto("https://example.com/home/"); pg.evaluate("localStorage.setItem('home-theme','garden'); localStorage.removeItem('g-region'); localStorage.removeItem('home-motion'); localStorage.removeItem('g-layout')")
    pg.goto("https://example.com/home/", wait_until="load"); pg.wait_for_timeout(4500)
    info = lambda: pg.evaluate("""() => ({gfull: document.documentElement.classList.contains('gfull'),
        scene: (document.querySelector('.gscene img')||{}).currentSrc?.split('/garden/')[1] || getComputedStyle(document.querySelector('.gscene')||document.body).backgroundImage.split('/garden/')[1]?.slice(0,40),
        crit: document.querySelectorAll('.gcrit').length, btn: document.getElementById('motion-btn')?.textContent,
        place: document.getElementById('gplace-sel')?.value})""")
    print("default:", info()); pg.screenshot(path="place-1-default.png")
    pg.select_option("#gplace-sel", "rockies"); pg.wait_for_timeout(2500); print("rockies:", info())
    pg.goto("https://example.com/home/", wait_until="load"); pg.wait_for_timeout(4000); print("reload keeps:", info())
    pg.click("#motion-btn"); pg.wait_for_timeout(9000); print("motion forced:", info())
    pg.screenshot(path="place-2-rockies.png")
    pg.select_option("#gplace-sel", ""); pg.evaluate("localStorage.removeItem('home-motion')")
    print("errors:", errs); b.close()
