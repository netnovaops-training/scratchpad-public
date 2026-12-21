"""12-19 beta: no frog cluster; the alligator moment still plays (rise, smile, sink). Signed in."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/frogs/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    sign_in(pg)
    pg.goto("https://example.com/home/ivy-beta/app/beta.html?time=day&wx=clear&xmas=0", wait_until="networkidle"); pg.wait_for_timeout(5000)
    print("moments", pg.evaluate("window.living.scene.moments.map(m => m.id + ':' + (m.story || []).length)"))
    pg.evaluate("window.living.moment('gator')")
    for t in (7, 11, 16):
        pg.wait_for_timeout(t * 1000 - (0 if t == 7 else (4000 if t == 11 else 5000)) if t == 7 else (4000 if t == 11 else 5000))
        pg.screenshot(path=OUT + f"gator-{t}.png")
    print("frog imgs shown", pg.evaluate("[...document.querySelectorAll('img,canvas')].filter(e => /frog/.test(e.src || '') && getComputedStyle(e).opacity > .05).length"))
    print("pageerrors", errs)
