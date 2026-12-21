"""Part 1/7 check: stars + eclipse on the local /home copy (C:/tmp/homedbg). Phone + desktop shots of the apps,
a frame mid-eclipse, reduced-motion click (must navigate with no layer), page errors."""
import subprocess, sys, time
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8931", "--bind", "127.0.0.1", "-d", "C:/tmp/homedbg"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, vp in (("phone", {"width": 390, "height": 844}), ("desktop", {"width": 1366, "height": 900})):
            pg = b.new_page(viewport=vp, device_scale_factor=1)
            errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
            pg.goto("http://127.0.0.1:8931/index.html"); pg.wait_for_timeout(4000)
            sec = pg.locator("#apps-sec"); sec.scroll_into_view_if_needed(); pg.wait_for_timeout(1500)
            n_lines = pg.evaluate("[...document.querySelectorAll('svg.constel path')].length")
            pg.locator(".shelf").nth(1).screenshot(path=f"C:/tmp/stars-{name}.png")
            pg.locator(".shelf").nth(0).screenshot(path=f"C:/tmp/stars-{name}-yours.png")
            # mid-eclipse frame: stop navigation by pointing the first card at a hash
            pg.evaluate("document.querySelectorAll('a.app')[3].setAttribute('href', '#x')")
            pg.locator("a.app").nth(3).click(); pg.wait_for_timeout(380)
            pg.screenshot(path=f"C:/tmp/stars-{name}-eclipse.png")
            pg.wait_for_timeout(900)
            print(name, "constellation paths", n_lines, "errors", errs, "url after", pg.url.split("/")[-1])
            pg.close()
        # reduced motion: no layer, immediate navigation
        ctx = b.new_context(reduced_motion="reduce"); pg = ctx.new_page()
        pg.goto("http://127.0.0.1:8931/index.html"); pg.wait_for_timeout(3000)
        pg.evaluate("document.querySelectorAll('a.app')[3].setAttribute('href', '#rm')")
        pg.locator("a.app").nth(3).click(); pg.wait_for_timeout(100)
        print("reduced motion: layers", pg.locator(".eclipse").count(), "url", pg.url.split("/")[-1],
              "anim", pg.evaluate("getComputedStyle(document.querySelector('.app .glyph'),'::before').animationName"))
        b.close()
finally:
    srv.terminate()
