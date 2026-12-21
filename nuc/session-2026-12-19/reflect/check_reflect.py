"""12-19 beta: the pond mirrors the eclipsed moon (copper) and a rainbow. Signed in, real GPU.
Saves full shots + the water half for: plain night, lunar totality, rainbow (?bow=1) and the same hour without."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/reflect/"
STATE = "() => { const s = window.gardenSky || {}; return { bow: +(s.bow || 0).toFixed(3), bowG: s.bowG, lunar: +(s.lunar || 0).toFixed(3) }; }"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" and "cloudflareinsights" not in m.text else None)
    sign_in(pg)
    base = "https://example.com/home/ivy-beta/app/beta.html?xmas=0&"
    for name, q, wait in (("night", "time=night&wx=clear", 8000),
                          ("lunar", "time=night&wx=clear&eclipse=lunar", 45000),
                          ("bow", "time=day&wx=clear&bow=1", 32000),
                          ("nobow", "time=day&wx=clear", 32000)):
        if len(sys.argv) > 1 and name not in sys.argv[1:]: continue   # e.g. check_reflect.py bow nobow
        pg.goto(base + q, wait_until="networkidle"); pg.wait_for_timeout(wait)
        pg.screenshot(path=OUT + f"rf-{name}.png")
        print(name, pg.evaluate(STATE))
    print("errors", errs)
