"""12-19: signed-in look at the lanterns beta add-on (night + evening + day), frame rate with and without, errors."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/lanterns/"
BASE = "https://example.com/home/ivy-beta/app/beta.html"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
    sign_in(pg)
    for q in ("add=lanterns&time=night", "add=lanterns&time=evening", "add=lanterns&time=day", "add=&time=night"):
        pg.goto(f"{BASE}?{q}", wait_until="networkidle"); pg.wait_for_timeout(5000)
        has = pg.locator("canvas.addon-lanterns").count()
        fps = pg.evaluate("""() => new Promise(ok => { let n = 0; const t0 = performance.now();
            (function f(t) { n++; if (t - t0 < 4000) requestAnimationFrame(f); else ok(+(n / 4).toFixed(1)); })(t0); })""")
        print(q, "canvas", has, "fps", fps)
        pg.screenshot(path=OUT + "shot-" + q.split("time=")[1] + ("-on" if "lanterns" in q else "-off") + ".jpg", type="jpeg", quality=80)
    pg.goto(f"{BASE}?add=lanterns&time=night", wait_until="networkidle"); pg.wait_for_timeout(5000)
    pg.locator(".stage").screenshot(path=OUT + "zoom-night.png")
    print("errors", errs[:5]); b.close()
