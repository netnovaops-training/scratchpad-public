"""12-18: rects of .lyr vs .base (photo) on the ivy-pond page, to map slot coordinates onto the water mask."""
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]); pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer&time=day&wx=clear"); pg.wait_for_timeout(8000)
    print(pg.evaluate("""(() => { const r = s => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect(); return [s, Math.round(b.x), Math.round(b.y), Math.round(b.width), Math.round(b.height)]; };
      return [r('.pic'), r('.base'), r('canvas.lyr'), r('.skyp'), r('.skyr'), r('.stage')]; })()"""))
    b.close()
