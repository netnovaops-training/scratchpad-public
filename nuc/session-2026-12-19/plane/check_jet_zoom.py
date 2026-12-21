"""12-19 beta: night jet close-up with the lights on (waits for a blink), plane crop + full frame. Signed in."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/plane/"
POS = """() => { const s = window.gardenSky, j = s.life.jets[0], b = document.querySelector('.skyx'); if (!j || !s.jet || s.jet[2] < .5) return null;
  const f = j.t / j.dur, x = j.x0 + (j.x1 - j.x0) * f, y = j.y0 + (j.y1 - j.y0) * f, r = b.getBoundingClientRect(), V = b.height / s.mirror[1];
  return { x: r.left + x * r.width, y: r.top + y * V / b.height * r.height }; }"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); sign_in(pg)
    pg.goto("https://example.com/home/ivy-beta/app/beta.html?xmas=0&wx=clear&plane=1&time=night", wait_until="networkidle"); pg.wait_for_timeout(30000)
    for _ in range(80):
        q = pg.evaluate(POS)
        if q and 120 < q["x"] < 1480 and 60 < q["y"] < 840: break
        pg.wait_for_timeout(100)
    print(q)
    pg.screenshot(path=OUT + "jet-zoom-full.png")
    pg.screenshot(path=OUT + "jet-zoom.png", clip={"x": q["x"] - 80, "y": q["y"] - 40, "width": 160, "height": 80})
