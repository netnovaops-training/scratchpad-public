"""12-20 beta page: every switch on by default, unchecking one puts it in ?off= (or drops it from ?add=), the scene
still runs, then Measure each fills the cost table. Signed in, real GPU."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/beta/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1400, "height": 1000}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    sign_in(pg)
    pg.goto("https://example.com/home/ivy-beta/", wait_until="networkidle"); pg.wait_for_timeout(3000)
    print("boxes", pg.evaluate("[...document.querySelectorAll('input[type=checkbox]')].map(b => b.value + ':' + (b.checked ? 1 : 0) + (b.disabled ? 'd' : '')).join(' ')"))
    pg.uncheck("input[value=jet]"); pg.uncheck("input[value=lanterns]"); pg.wait_for_timeout(500)
    print("src", pg.evaluate("document.getElementById('app').getAttribute('src')"))
    pg.wait_for_timeout(6000)
    fr = pg.frame_locator("#app")
    print("off in app", pg.evaluate("[...document.getElementById('app').contentWindow.Living.off].join(',')"))
    pg.check("input[value=jet]"); pg.check("input[value=lanterns]")
    def wait_free(sel, secs):   # CSP blocks wait_for_function strings (eval): poll instead
        for _ in range(secs):
            pg.wait_for_timeout(1000)
            if not pg.evaluate(f"() => document.querySelector('{sel}').disabled"): return
    pg.click("#measure"); pg.wait_for_timeout(1500); wait_free("#measure", 60)
    print(pg.inner_text("#perf"))
    pg.click("#each"); pg.wait_for_timeout(1500); wait_free("#each", 1500)
    print(pg.inner_text("#costs"))
    pg.screenshot(path=OUT + "switches-page.png", full_page=True)
    print("pageerrors", errs)
