"""AFK #4: night sky brightness step at the sky strip / photo join. Mean sky brightness per row (sky columns only)."""
import sys, io
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
from PIL import Image
URL = sys.argv[1] if len(sys.argv) > 1 else "https://relax.example.com/living.html?scene=ivy-pond&time=night&wx=clear"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); sign_in(pg)
    pg.goto(URL, wait_until="networkidle"); pg.wait_for_timeout(9000)
    info = pg.evaluate("""() => { const s = document.querySelector('.stage'), r = s.getBoundingClientRect();
      const k = document.querySelector('canvas.skyr, .skyr'); const kr = k ? k.getBoundingClientRect() : null;
      return { stage: [r.top, r.height], strip: kr && [kr.top, kr.height] }; }""")
    print(info)
    im = Image.open(io.BytesIO(pg.screenshot())).convert("L"); im.save("D:/scratchpad/nuc/session-2026-12-19/seam-night.png")
    W, H = im.size; px = im.load()
    cols = range(int(W * .35), int(W * .6), 2)   # open sky between the tree crowns
    rows = [sum(px[x, y] for x in cols) / len(cols) for y in range(H)]
    for y in range(0, min(H, 420), 6): print(y, round(rows[y], 1), "#" * int(rows[y] / 2))
