"""12-19 beta: cat's paws + swell. Calm vs windy, same hour; two frames 1 s apart in wind to see them drift. Signed in."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/reflect/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("console", lambda m: errs.append(m.text[:300]) if m.type == "error" and "cloudflareinsights" not in m.text and "ERR_NAME" not in m.text else None)
    sign_in(pg)
    for wx in sys.argv[1:] or ("calm", "wind"):
        force = wx == "gale"; wx = "wind" if force else wx
        pg.goto(f"https://example.com/home/ivy-beta/app/beta.html?xmas=0&time=day&wx={wx}", wait_until="networkidle"); pg.wait_for_timeout(9000)
        if force: pg.evaluate("Object.defineProperty(window.gardenSky, 'wind', { get: () => .95, set: () => {} })"); pg.wait_for_timeout(3000); wx = "gale"
        print(wx, "wind", pg.evaluate("+window.gardenSky.wind.toFixed(2)"))
        pg.screenshot(path=OUT + f"paw-{wx}-0.png", clip={"x": 160, "y": 330, "width": 1280, "height": 420})
        pg.wait_for_timeout(1500); pg.screenshot(path=OUT + f"paw-{wx}-1.png", clip={"x": 160, "y": 330, "width": 1280, "height": 420})
    print("errors", errs)
