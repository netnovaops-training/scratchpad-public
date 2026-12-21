"""12-20 afk: sun / moon cover, old readback (before.html) vs CPU sampling (beta.html), same scene; 10 s of values
every 0.5 s from window.gardenSky. Usage: check_cover.py <query>"""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
q = sys.argv[1]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200])); sign_in(pg)
    for page in ("before", "beta"):
        pg.goto(f"https://example.com/home/ivy-beta/app/{page}.html{q}", wait_until="load"); pg.wait_for_timeout(10000)
        v = []
        for _ in range(20):
            v.append(pg.evaluate("() => { const s = window.gardenSky || {}; return [+(s.sunCover || 0).toFixed(3), +(s.moonCover || 0).toFixed(3), s.sunPos ? +s.sunPos.x.toFixed(3) : null]; }")); pg.wait_for_timeout(500)
        print(page, "sun", [x[0] for x in v]); print(page, "moon", [x[1] for x in v][:8], "sunx", v[0][2])
    print("pageerrors", errs)
