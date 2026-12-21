"""12-19 beta: the moon is behind leaves at test hours, so record the engine's drawImage calls on the lunar strip
(?eclipse=lunar 90 s loop) and print which cell plays at each stage, with its alpha. Signed in."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
HOOK = """(() => { const d = CanvasRenderingContext2D.prototype.drawImage; window.__ecl = [];
  CanvasRenderingContext2D.prototype.drawImage = function (im, ...a) {
    if (im && im.src && /eclipse-lunar-strip/.test(im.src) && a.length === 8) { const C = im.width / 8;
      window.__ecl.push([Math.round(performance.now() / 1000), (a[1] / C) * 8 + a[0] / C, +this.globalAlpha.toFixed(2), Math.round(a[6])]); if (window.__ecl.length > 4000) window.__ecl.splice(0, 2000); }
    return d.call(this, im, ...a); }; })()"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    sign_in(pg); pg.add_init_script(HOOK)
    pg.goto("https://example.com/home/ivy-beta/app/beta.html?time=night&wx=clear&eclipse=lunar", wait_until="networkidle")
    seen = {}
    for _ in range(9):
        pg.wait_for_timeout(10000)
        for t, cell, al, size in pg.evaluate("window.__ecl.splice(0)"):
            seen.setdefault(t // 5 * 5, set()).add((cell, al if al < 1 else 1, size))
    for t in sorted(seen):
        cs = sorted(seen[t]); print(t, "cells", sorted({c for c, _, _ in cs}), "disc px", sorted({s for _, _, s in cs}))
    print("pageerrors", errs)
