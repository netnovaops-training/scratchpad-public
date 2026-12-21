"""12-18 quick look at the live lake: clear summer night (Milky Way, shooting star) and summer day (pollen).
Run: pass-cli run --env-file .../crawl.refs -- python look.py OUTDIR"""
import sys, os
from playwright.sync_api import sync_playwright
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
OUT = sys.argv[1]
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--enable-gpu", "--use-angle=d3d11"]); pg = b.new_page(viewport={"width": 1600, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    if not sign_in(pg): sys.exit("sign-in failed")
    pg.goto("https://gallery.example.com/screen/living.html?scene=ivy-pond&fit=fill"); pg.wait_for_timeout(6000)
    S = lambda k, v: pg.evaluate(f"window.gardenSet('{k}','{v}')")
    S("season", "summer"); S("weather", "sun"); S("time", "day"); pg.wait_for_timeout(5000)
    pg.screenshot(path=os.path.join(OUT, "look-day.png"))
    S("time", "night"); pg.wait_for_timeout(5000); pg.evaluate("window.gardenMeteor()"); pg.wait_for_timeout(350)
    pg.screenshot(path=os.path.join(OUT, "look-night.png"))
    print("errors", errs[:5], "units", pg.evaluate("(() => { const c = document.createElement('canvas').getContext('webgl'); return c && c.getParameter(c.MAX_TEXTURE_IMAGE_UNITS); })()"))
    b.close()
