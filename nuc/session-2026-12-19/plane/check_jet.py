"""12-19 beta: ?plane=1 jet crosses (any direction), blinking red/green lights, trails, reflection streaks. Signed in."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/plane/"
ST = "() => { const s = window.gardenSky, j = s.life.jets[0]; return { jet: s.jet && s.jet.map(v => +v.toFixed(3)), path: j && [j.x0, j.y0, j.x1, j.y1, j.dur].map(v => +v.toFixed(2)), t: j && +j.t.toFixed(1) }; }"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=1); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    sign_in(pg)
    for tod in sys.argv[1:] or ("night", "day"):
        pg.goto(f"https://example.com/home/ivy-beta/app/beta.html?xmas=0&wx=clear&plane=1&time={tod}", wait_until="networkidle")
        for k, at in enumerate((25, 45)):
            pg.wait_for_timeout(max(0, at * 1000 - int(pg.evaluate("performance.now()"))))
            pg.screenshot(path=OUT + f"jet-{tod}-{k}.png"); print(tod, at, pg.evaluate(ST))
    print("pageerrors", errs)
