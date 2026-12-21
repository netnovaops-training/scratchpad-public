"""12-19 beta: live pond mirror of the drawn sky + treeline. Day / evening / night, mirror on vs ?mirror=0. Signed in.
Usage: check_mirror.py [names...]"""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/reflect/"
ST = "() => { const s = window.gardenSky || {}; return { mirror: s.mirror && s.mirror.map(v => +v.toFixed(3)), birds: (s.life && s.life.flocks.length) || 0 }; }"
SHOTS = (("day", "time=day&wx=clear"), ("day-off", "time=day&wx=clear&mirror=0"),
         ("eve", "time=evening&wx=partly"), ("night", "time=night&wx=clear"), ("night-off", "time=night&wx=clear&mirror=0"))
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("console", lambda m: errs.append(m.text[:300]) if m.type in ("error", "warning") and "cloudflareinsights" not in m.text else None)
    sign_in(pg)
    for name, q in SHOTS:
        if len(sys.argv) > 1 and name not in sys.argv[1:]: continue
        pg.goto("https://example.com/home/ivy-beta/app/beta.html?xmas=0&" + q, wait_until="networkidle"); pg.wait_for_timeout(9000)
        if "day" in name: pg.evaluate("window.gardenSky.life && window.gardenSky.life.flock()"); pg.wait_for_timeout(4000)
        pg.screenshot(path=OUT + f"mr-{name}.png"); print(name, pg.evaluate(ST))
    print("errors", errs)
