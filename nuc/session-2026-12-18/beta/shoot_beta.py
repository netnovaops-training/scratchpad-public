"""12-18 ivy-pond beta: one screenshot per numbered change, from the worktree engine (127.0.0.1:8598).
Pinned to a summer day in clear weather (Jason 12-18); a change that is about time or weather sets its own.
Usage: python shoot_beta.py [only-number ...]   -> shots/NN.jpg"""
import sys, os
from playwright.sync_api import sync_playwright
from PIL import Image
BASE = "http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer"
# n, url extras, crop (x, y, w, h as fractions of the 1440x900 page), js to run first, wait ms
SHOTS = [
 (1, "&time=day&wx=clear", (.06, .2, .88, .5), "", 4000),        # scene-matched plants overall
 (2, "&time=day&wx=wind", (.06, .25, .88, .3), "", 4000),        # back grass band of separate clumps
 (3, "&time=day&wx=clear", (.3, .4, .64, .45), "", 4000),        # water lilies / lotus + reflections
 (4, "&time=day&wx=clear", (.08, .45, .45, .55), "", 4000),         # tall flowers near bank (hydrangea etc.)
 (5, "&time=day&wx=clear", (.2, .2, .6, .3), "", 4000),          # far-bank trees with distance haze
 (6, "&time=day&wx=clear", (.25, .25, .25, .2), "", 4000),       # tinted bases + trunk skins (close crop)
 (7, "&time=day&wx=breeze", (.3, .38, .6, .35), "", 4000),       # reflections without stripes
 (8, "&time=day&wx=clear", (.06, 0, .88, .45), """(() => { const l = window.gardenSky.life; let g; for (let k = 0; k < 60; k++) { l.flocks.length = 0; l.flock(); g = l.flocks[0]; if (g.raven && g.birds.length > 4) break; }
   g.x = .5; g.y = .14; g.vx = -.012; g.vy = .004; g.life = 60; g.away = false; g.t = 3; })()""", 3500),   # ravens
 (9, "&time=evening&wx=clear", (.06, .2, .88, .5), "", 5000),    # evening dimming of new pieces
 (10, "&time=day&wx=storm", (.06, .2, .88, .5), "", 5000),       # storm: stronger bend and gusts
]
only = {int(a) for a in sys.argv[1:]}
os.makedirs("shots", exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    for n, q, (x, y, w, h), js, wait in SHOTS:
        if only and n not in only: continue
        pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE + q); pg.wait_for_timeout(9000)
        if js: pg.evaluate(js)
        pg.wait_for_timeout(wait)
        pg.screenshot(path="shots/tmp.png")
        im = Image.open("shots/tmp.png").convert("RGB"); W, H = im.size
        im.crop((int(x * W), int(y * H), int((x + w) * W), int((y + h) * H))).save(f"shots/{n:02d}.jpg", quality=84)
        print(n, "ok", "errors:", errs); pg.close()
    b.close()
